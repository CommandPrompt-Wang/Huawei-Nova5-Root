#include <linux/err.h>
#include <linux/fs.h>
#include <linux/mm.h>
#include <linux/slab.h>
#include <linux/uaccess.h>
#include <linux/version.h>
#include <linux/spinlock.h>
#include <linux/mm.h>
#include <linux/hisi/prmem.h>
#include <asm/pgtable.h>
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
typedef int (*change_prmem_fn)(unsigned long start, unsigned long size,
                               pgprot_t set_mask, pgprot_t clear_mask);

static int __nocfi ksu_pool_set_perms(bool make_rw)
{
    struct prmem_pool *pool;
    struct prmem_node *node;
    change_prmem_fn fn;
    unsigned long addr;
    int n = 0;

    addr = find_kernel_symbol_exact("selinux_pool");
    if (!addr)
        return 0;
    pool = (struct prmem_pool *)addr;
    addr = find_kernel_symbol_exact("__change_prmem_common");
    if (!addr)
        return 0;
    fn = (change_prmem_fn)addr;
    for (node = pool->pmalloc_list; node; node = node->next) {
        unsigned long s = node->start & PAGE_MASK;
        unsigned long e = (node->start + node->size + PAGE_SIZE - 1) & PAGE_MASK;
        int ret = make_rw ? fn(s, e - s, __pgprot(PTE_WRITE), __pgprot(PTE_RDONLY))
                          : fn(s, e - s, __pgprot(PTE_RDONLY), __pgprot(PTE_WRITE));
        if (ret) {
            ksu_log("R1 pool %s node %lx size %lx ret %d\n",
                    make_rw ? "rw" : "ro", node->start, node->size, ret);
            return 0;
        }
        n++;
    }
    ksu_log("R1 pool %s nodes=%d\n", make_rw ? "rw" : "ro", n);
    return n;
}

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

/* 4.14 minimal test: add one type under policy_rwlock. */
void apply_kernelsu_rules(void)
{
    unsigned long addr;
    unsigned long flags;
    struct policydb *db;
    rwlock_t *policy_rwlock;

    ksu_log("R1 min apply start\n");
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
    if (!ksu_pool_set_perms(true)) {
        ksu_log("R1 selinux_pool/__change_prmem_common failed, skip\n");
        return;
    }
    write_lock_irqsave(policy_rwlock, flags);
    ksu_apply_rules(db);
    write_unlock_irqrestore(policy_rwlock, flags);
    ksu_pool_set_perms(false);
    ksu_log("R1 min rules applied\n");
    ksu_reset_avc();
}

int handle_sepolicy(void __user *user_data, u64 data_len)
{
    (void)user_data;
    (void)data_len;
    return -ENOSYS;
}
