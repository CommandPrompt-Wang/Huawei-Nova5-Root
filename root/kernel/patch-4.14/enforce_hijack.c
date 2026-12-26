// SPDX-License-Identifier: GPL-2.0
/*
 * Route 3 interface seizure (temporary experiment): take over the
 * /sys/fs/selinux/enforce read/write interface on kernels where
 * CONFIG_SECURITY_SELINUX_DEVELOP is off.
 *
 * setenforce(0) writes "0" to enforce, getenforce reads it.  The kernel
 * compiles selinux_enforcing as a constant 1 and sel_write_enforce is NULL,
 * so the real interface cannot change state.  We hook read/write in
 * sys_call_table and emulate the interface: the module keeps its own
 * simulated enforce bit (default 1, i.e. Enforcing, so observation is
 * unaffected until someone runs setenforce 0).
 *
 * This only seizes the interface; it does not alter real SELinux decisions.
 */
#include <linux/kernel.h>
#include <linux/fs.h>
#include <linux/file.h>
#include <linux/uaccess.h>
#include <linux/string.h>
#include <linux/errno.h>
#include <asm/ptrace.h>

#include "klog.h"
#include "infra/symbol_resolver.h"
#include "hook/syscall_hook.h"
#include "feature/enforce_hijack.h"

/* Route 1 (COW sepolicy) applies the real permissive change; see rules414.c */
extern void ksu_control_permissive(bool permissive);

static int ksu_sim_enforce = 1; /* 1 = Enforcing (default), 0 = simulated Permissive */
static const struct file_operations *ksu_sel_enforce_ops;
static bool ksu_enforce_hook_installed;

static bool ksu_is_enforce_file(struct file *file)
{
    struct super_block *sb;
    struct dentry *de;

    if (!file)
        return false;
    if (ksu_sel_enforce_ops && file->f_op == ksu_sel_enforce_ops)
        return true;
    if (!file->f_inode)
        return false;
    sb = file->f_inode->i_sb;
    de = file->f_path.dentry;
    if (!sb || !sb->s_type || !sb->s_type->name || !de || !de->d_name.name)
        return false;
    return !strcmp(sb->s_type->name, "selinuxfs") &&
           !strcmp(de->d_name.name, "enforce");
}

static long ksu_enforce_read_sim(char __user *buf, size_t count, loff_t *ppos)
{
    char tmp[8];
    int len = scnprintf(tmp, sizeof(tmp), "%d", ksu_sim_enforce);

    if (*ppos >= len)
        return 0;
    if (count > (size_t)(len - *ppos))
        count = len - *ppos;
    if (copy_to_user(buf, tmp + *ppos, count))
        return -EFAULT;
    *ppos += count;
    return count;
}

static long ksu_enforce_write_sim(const char __user *buf, size_t count)
{
    char tmp[8];
    const char *s;
    int val;

    if (count == 0 || count >= sizeof(tmp))
        return -EINVAL;
    if (copy_from_user(tmp, buf, count))
        return -EFAULT;
    tmp[count] = '\0';
    s = strstrip(tmp);
    if (kstrtoint(s, 10, &val) || (val != 0 && val != 1))
        return -EINVAL;
    ksu_sim_enforce = val;
    ksu_control_permissive(val == 0);
    pr_info("ksu: simulated selinux enforce=%d\n", ksu_sim_enforce);
    return count;
}

static long __nocfi ksu_414_read_direct(int fd, char __user *buf, size_t count)
{
    struct file *file = fget(fd);

    if (file) {
        if (ksu_is_enforce_file(file)) {
            long ret = ksu_enforce_read_sim(buf, count, &file->f_pos);
            fput(file);
            return ret;
        }
        fput(file);
    }
    {
        struct pt_regs regs;
        memset(&regs, 0, sizeof(regs));
        regs.regs[0] = (unsigned long)(long)fd;
        regs.regs[1] = (unsigned long)buf;
        regs.regs[2] = count;
        return ksu_syscall_call(__NR_read, &regs);
    }
}

static long __nocfi ksu_414_write_direct(int fd, const char __user *buf, size_t count)
{
    struct file *file = fget(fd);

    if (file) {
        if (ksu_is_enforce_file(file)) {
            long ret = ksu_enforce_write_sim(buf, count);
            fput(file);
            return ret;
        }
        fput(file);
    }
    {
        struct pt_regs regs;
        memset(&regs, 0, sizeof(regs));
        regs.regs[0] = (unsigned long)(long)fd;
        regs.regs[1] = (unsigned long)buf;
        regs.regs[2] = count;
        return ksu_syscall_call(__NR_write, &regs);
    }
}

void __init ksu_enforce_hijack_init(void)
{
    unsigned long ops;

    ops = find_kernel_symbol_exact("sel_enforce_ops");
    if (!ops)
        ops = (unsigned long)ksu_resolve_symbol_for_functable_hook("sel_enforce_ops");
    ksu_sel_enforce_ops = (const struct file_operations *)ops;

    ksu_syscall_table_hook(__NR_read, (syscall_fn_t)ksu_414_read_direct, NULL);
    ksu_syscall_table_hook(__NR_write, (syscall_fn_t)ksu_414_write_direct, NULL);
    ksu_enforce_hook_installed = true;
    pr_info("ksu: enforce interface hook installed (ops=%px, sim=%d)\n",
            (void *)ops, ksu_sim_enforce);
}

void __exit ksu_enforce_hijack_exit(void)
{
    if (!ksu_enforce_hook_installed)
        return;
    ksu_syscall_table_unhook(__NR_write);
    ksu_syscall_table_unhook(__NR_read);
    ksu_enforce_hook_installed = false;
    pr_info("ksu: enforce interface hook removed\n");
}
