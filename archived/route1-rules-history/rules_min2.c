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
    bool ok;

    ok = ksu_type(db, "unshare_lock_file", "file_type");
    ksu_log("R1 min add_type unshare_lock_file ok=%d\n", ok);
}

/* 4.14 minimal test: add one type via copy-on-write under policy_rwlock. */
void apply_kernelsu_rules(void)
{
    unsigned long addr;
    unsigned long flags;
    struct policydb *db;
    rwlock_t *policy_rwlock;

    ksu_log("R1 min2 apply start\n");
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
    ksu_log("R1 min2 rules applied\n");
    ksu_reset_avc();
}

int handle_sepolicy(void __user *user_data, u64 data_len)
{
    (void)user_data;
    (void)data_len;
    return -ENOSYS;
}
