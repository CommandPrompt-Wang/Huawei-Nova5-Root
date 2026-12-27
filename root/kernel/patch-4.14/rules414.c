#include <linux/err.h>
#include <linux/fs.h>
#include <linux/mm.h>
#include <linux/slab.h>
#include <linux/uaccess.h>
#include <linux/version.h>
#include <linux/spinlock.h>
#include "klog.h" // IWYU pragma: keep
#include "selinux/selinux.h"
#include "selinux/sepolicy.h"
#include "infra/symbol_resolver.h"
#include "ss/policydb.h"

struct selinux_policy;
struct selinux_policy *backup_sepolicy;

void ksu_log(const char *fmt, ...);

typedef int (*avc_ss_reset_fn)(u32 seqno);
typedef void (*selnl_notify_fn)(u32 seqno);
typedef int (*selinux_status_update_fn)(u32 seqno);
typedef void (*selinux_xfrm_notify_fn)(void);

static void __nocfi ksu_reset_avc(void)
{
    unsigned long addr;

    addr = find_kernel_symbol_exact("avc_ss_reset");
    if (addr) {
        ((avc_ss_reset_fn)addr)(0);
        ksu_log("R1 avc_ss_reset ok\n");
    } else {
        ksu_log("R1 avc_ss_reset missing\n");
    }
    addr = find_kernel_symbol_exact("selnl_notify_policyload");
    if (addr)
        ((selnl_notify_fn)addr)(0);
    addr = find_kernel_symbol_exact("selinux_status_update_policyload");
    if (addr)
        ((selinux_status_update_fn)addr)(0);
    addr = find_kernel_symbol_exact("selinux_xfrm_notify_policyload");
    if (addr)
        ((selinux_xfrm_notify_fn)addr)();
}

static void ksu_apply_rules(struct policydb *db)
{
    /* new types: Zygisk Next / LSPosed sepolicy.rule + ksu domain */
    ksu_type(db, "unshare_lock_file", "file_type");
    ksu_type(db, "lsposed_file", "file_type");
    ksu_typeattribute(db, "lsposed_file", "mlstrustedobject");
    ksu_type(db, "ksu", "domain");
    ksu_type(db, "ksu_file", "file_type");
    ksu_typeattribute(db, "ksu_file", "mlstrustedobject");
    ksu_type(db, "xposed_file", "file_type");
    ksu_typeattribute(db, "xposed_file", "mlstrustedobject");
    ksu_type(db, "xposed_data", "file_type");
    ksu_typeattribute(db, "xposed_data", "mlstrustedobject");

    /* permissive domains for the validation (revisit later) */
    ksu_permissive(db, "shell");
    ksu_permissive(db, "system_server");
    ksu_permissive(db, "zygote");
    ksu_permissive(db, "installd");
    ksu_permissive(db, "ksu");

    /* Zygisk Next sepolicy.rule */
    ksu_allow(db, "system_server", "system_server", "process", "execmem");
    ksu_allow(db, "zygote", "zygote", "process", "execmem");
    ksu_allow(db, "zygote", "zygote", "capability", "sys_chroot");
    ksu_allow(db, "zygote", "nsfs", "file", "open");
    ksu_allow(db, "zygote", "nsfs", "file", "read");
    ksu_allow(db, "zygote", "unlabeled", "file", "open");
    ksu_allow(db, "zygote", "unlabeled", "file", "read");
    ksu_allow(db, "zygote", "unlabeled", "file", "getattr");
    ksu_allow(db, "zygote", "unshare_lock_file", "file", "read");
    ksu_allow(db, "zygote", "unshare_lock_file", "file", "write");
    ksu_allow(db, "zygote", "unshare_lock_file", "file", "lock");

    /* LSPosed sepolicy.rule */
    ksu_allow(db, "domain", "lsposed_file", "dir", NULL);
    ksu_allow(db, "domain", "lsposed_file", "file", NULL);
    ksu_allow(db, "system_server", "apk_data_file", "file", "execute");
    ksu_allow(db, "installd", "dex2oat", "process2", "nosuid_transition");

    /* Vector sepolicy.rule, plus the app-domain lookup needed by the
     * direct app-to-daemon bridge (HarmonyOS/Maple adaptation). */
    ksu_allow(db, "appdomain", "default_android_service", "service_manager", "find");
    ksu_allow(db, "dex2oat", "dex2oat_exec", "file", "execute_no_trans");
    ksu_allow(db, "dex2oat", "system_linker_exec", "file", "execute_no_trans");
    ksu_allow(db, "shell", "shell", "dir", "write");
    ksu_allow(db, "dex2oat", "xposed_file", "file", NULL);
    ksu_allow(db, "dex2oat", "xposed_file", "dir", NULL);
    ksu_allow(db, "installd", "xposed_file", "file", NULL);
    ksu_allow(db, "installd", "xposed_file", "dir", NULL);
    ksu_allow(db, "isolated_app", "xposed_file", "file", NULL);
    ksu_allow(db, "isolated_app", "xposed_file", "dir", NULL);
    ksu_allow(db, "shell", "xposed_file", "file", NULL);
    ksu_allow(db, "shell", "xposed_file", "dir", NULL);
    ksu_allow(db, "dex2oat", "unlabeled", "file", NULL);
    ksu_allow(db, "dex2oat", "tmpfs", "file", NULL);
    ksu_allow(db, "zygote", "dex2oat", "unix_stream_socket", NULL);
    ksu_allow(db, "domain", "xposed_data", "file", NULL);
    ksu_allow(db, "domain", "xposed_data", "dir", NULL);
    ksu_allow(db, "system_server", "default_android_service", "service_manager", "find");

    /* basic KernelSU rules for the ksu domain */
    ksu_allow(db, "domain", "ksu_file", NULL, NULL);
    ksu_allow(db, "domain", "ksu", "binder", NULL);
    ksu_allow(db, "init", "ksu", NULL, NULL);
}

/* 4.14: edit the live policydb with kmalloc-backed additions. */
void apply_kernelsu_rules(void)
{
    unsigned long addr;
    unsigned long flags;
    struct policydb *db;
    rwlock_t *policy_rwlock;

    ksu_log("R1 apply start\n");
    addr = find_kernel_symbol_exact("policydb");
    if (!addr) {
        ksu_log("R1 policydb symbol missing\n");
        return;
    }
    db = (struct policydb *)addr;
    addr = find_kernel_symbol_exact("policy_rwlock");
    if (!addr) {
        ksu_log("R1 policy_rwlock symbol missing, skip\n");
        return;
    }
    policy_rwlock = (rwlock_t *)addr;
    write_lock_irqsave(policy_rwlock, flags);
    ksu_apply_rules(db);
    write_unlock_irqrestore(policy_rwlock, flags);
    ksu_log("R1 rules applied\n");
    ksu_reset_avc();
}

/* Route 3: setenforce(0) makes every type permissive via the COW policydb;
 * setenforce(1) restores the permissive set snapshotted before setenforce(0). */
extern bool ksu_apply_permissive_toggle(struct policydb *db, bool permissive);

void ksu_control_permissive(bool permissive)
{
    unsigned long addr;
    unsigned long flags;
    struct policydb *db;
    rwlock_t *policy_rwlock;

    addr = find_kernel_symbol_exact("policydb");
    if (!addr) {
        ksu_log("R1 permissive: policydb symbol missing\n");
        return;
    }
    db = (struct policydb *)addr;
    addr = find_kernel_symbol_exact("policy_rwlock");
    if (!addr) {
        ksu_log("R1 permissive: policy_rwlock symbol missing\n");
        return;
    }
    policy_rwlock = (rwlock_t *)addr;
    write_lock_irqsave(policy_rwlock, flags);
    ksu_apply_permissive_toggle(db, permissive);
    write_unlock_irqrestore(policy_rwlock, flags);
    ksu_log("R1 permissive=%d\n", permissive);
    ksu_reset_avc();
}

int handle_sepolicy(void __user *user_data, u64 data_len)
{
    (void)user_data;
    (void)data_len;
    return -ENOSYS;
}
