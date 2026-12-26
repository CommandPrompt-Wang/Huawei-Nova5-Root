#include <linux/err.h>
#include <linux/fs.h>
#include <linux/mm.h>
#include <linux/module.h>
#include <linux/slab.h>
#include <linux/uaccess.h>
#include <linux/version.h>
#include <linux/spinlock.h>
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

typedef int (*change_prmem_fn)(unsigned long start, unsigned long size,
                               pgprot_t set_mask, pgprot_t clear_mask);

static int __nocfi ksu_probe(void)
{
    struct prmem_pool *pool;
    struct prmem_node *node;
    change_prmem_fn fn;
    unsigned long addr;
    int i = 0, ret;

    pr_info("R1P probe start\n");
    addr = find_kernel_symbol_exact("selinux_pool");
    pr_info("R1P selinux_pool=%lx\n", addr);
    if (!addr)
        return 0;
    pool = (struct prmem_pool *)addr;
    addr = find_kernel_symbol_exact("__change_prmem_common");
    pr_info("R1P __change_prmem_common=%lx\n", addr);
    if (!addr)
        return 0;
    fn = (change_prmem_fn)addr;
    for (node = pool->pmalloc_list; node; node = node->next) {
        pr_info("R1P node%d start=%lx size=%lx\n", i, node->start, node->size);
        i++;
    }
    node = pool->pmalloc_list;
    if (!node)
        return 0;
    ret = fn(node->start, node->size, __pgprot(PTE_WRITE), __pgprot(PTE_RDONLY));
    pr_info("R1P rw ret=%d\n", ret);
    if (!ret) {
        u64 *p = (u64 *)(node->start + 0x392670);
        u64 v = *p;
        pr_info("R1P test addr=%px old=%llx\n", p, (unsigned long long)v);
        *p = v;
        pr_info("R1P write ok\n");
        ret = fn(node->start, node->size, __pgprot(PTE_RDONLY), __pgprot(PTE_WRITE));
        pr_info("R1P ro ret=%d\n", ret);
    }
    pr_info("R1P probe done\n");
    return 0;
}

void apply_kernelsu_rules(void)
{
    ksu_probe();
}

int handle_sepolicy(void __user *user_data, u64 data_len)
{
    (void)user_data;
    (void)data_len;
    return -ENOSYS;
}
