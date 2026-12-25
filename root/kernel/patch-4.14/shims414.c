/* 4.14 runtime shims: define the unexported kernel symbols SukiSU references,
 * forwarding to the real addresses resolved with kallsyms_lookup_name()
 * (exported GPL on 4.14). */
#include <linux/module.h>
#include <linux/kernel.h>
#include <linux/kallsyms.h>
#include <linux/sched.h>
#include <linux/sched/task.h>
#include <linux/sched/signal.h>
#include <linux/sched/user.h>
#include <linux/cred.h>
#include <linux/pid.h>
#include <linux/fs.h>
#include <linux/fsnotify_backend.h>
#include <linux/proc_ns.h>
#include <linux/task_work.h>
#include <linux/mount.h>
#include <linux/namei.h>
#include <linux/seccomp.h>
#include <linux/tracepoint.h>
#include <linux/lsm_audit.h>
#include <linux/uaccess.h>
#include <asm/fixmap.h>
#include <asm/cacheflush.h>
#include <asm/ptrace.h>

#include "security.h"
#include "avc.h"

static unsigned long ksu_kln(const char *name)
{
    return kallsyms_lookup_name(name);
}

#define RESOLVE_FN(p, symbol)                                                          \
    do {                                                                               \
        if (unlikely(!(p))) {                                                          \
            (p) = (__typeof__(p))ksu_kln(symbol);                                      \
            if (unlikely(!(p)))                                                        \
                pr_err("KernelSU: 4.14 shim: cannot resolve %s\n", symbol);            \
        }                                                                              \
    } while (0)

/* ---------------------------------------------------------------- kallsyms */

static const char *(*p_kallsyms_lookup)(unsigned long, unsigned long *, unsigned long *, char **, char *);

const char *kallsyms_lookup(unsigned long addr, unsigned long *symbolsize, unsigned long *offset, char **modname,
                            char *namebuf)
{
    RESOLVE_FN(p_kallsyms_lookup, "kallsyms_lookup");
    return p_kallsyms_lookup ? p_kallsyms_lookup(addr, symbolsize, offset, modname, namebuf) : NULL;
}

static int (*p_kallsyms_lookup_size_offset)(unsigned long, unsigned long *, unsigned long *);

int kallsyms_lookup_size_offset(unsigned long addr, unsigned long *symbolsize, unsigned long *offset)
{
    RESOLVE_FN(p_kallsyms_lookup_size_offset, "kallsyms_lookup_size_offset");
    return p_kallsyms_lookup_size_offset ? p_kallsyms_lookup_size_offset(addr, symbolsize, offset) : 0;
}

/* -------------------------------------------------------------- task_work */

static int (*p_task_work_add)(struct task_struct *, struct callback_head *, bool);

int task_work_add(struct task_struct *task, struct callback_head *twork, bool notify)
{
    RESOLVE_FN(p_task_work_add, "task_work_add");
    return p_task_work_add ? p_task_work_add(task, twork, notify) : -ENOSYS;
}

/* --------------------------------------------------------------- fsnotify */

static struct fsnotify_group *(*p_fsnotify_alloc_group)(const struct fsnotify_ops *);
static void (*p_fsnotify_init_mark)(struct fsnotify_mark *, struct fsnotify_group *);
static int (*p_fsnotify_add_mark)(struct fsnotify_mark *, struct inode *, struct vfsmount *, int);
static void (*p_fsnotify_destroy_mark)(struct fsnotify_mark *, struct fsnotify_group *);
static void (*p_fsnotify_put_mark)(struct fsnotify_mark *);
static void (*p_fsnotify_destroy_group)(struct fsnotify_group *);

struct fsnotify_group *fsnotify_alloc_group(const struct fsnotify_ops *ops)
{
    RESOLVE_FN(p_fsnotify_alloc_group, "fsnotify_alloc_group");
    return p_fsnotify_alloc_group ? p_fsnotify_alloc_group(ops) : ERR_PTR(-ENOSYS);
}

void fsnotify_init_mark(struct fsnotify_mark *mark, struct fsnotify_group *group)
{
    RESOLVE_FN(p_fsnotify_init_mark, "fsnotify_init_mark");
    if (p_fsnotify_init_mark)
        p_fsnotify_init_mark(mark, group);
}

int fsnotify_add_mark(struct fsnotify_mark *mark, struct inode *inode, struct vfsmount *mnt, int allow_dups)
{
    RESOLVE_FN(p_fsnotify_add_mark, "fsnotify_add_mark");
    return p_fsnotify_add_mark ? p_fsnotify_add_mark(mark, inode, mnt, allow_dups) : -ENOSYS;
}

void fsnotify_destroy_mark(struct fsnotify_mark *mark, struct fsnotify_group *group)
{
    RESOLVE_FN(p_fsnotify_destroy_mark, "fsnotify_destroy_mark");
    if (p_fsnotify_destroy_mark)
        p_fsnotify_destroy_mark(mark, group);
}

void fsnotify_put_mark(struct fsnotify_mark *mark)
{
    RESOLVE_FN(p_fsnotify_put_mark, "fsnotify_put_mark");
    if (p_fsnotify_put_mark)
        p_fsnotify_put_mark(mark);
}

void fsnotify_destroy_group(struct fsnotify_group *group)
{
    RESOLVE_FN(p_fsnotify_destroy_group, "fsnotify_destroy_group");
    if (p_fsnotify_destroy_group)
        p_fsnotify_destroy_group(group);
}

/* ---------------------------------------------------------- task/pid/cred */

static const struct cred *(*p_get_task_cred)(struct task_struct *);
static void (*p_change_pid)(struct task_struct *, enum pid_type, struct pid *);
static struct user_struct *(*p_alloc_uid)(kuid_t);
static void (*p_free_uid)(struct user_struct *);
static void *(*p_ns_get_path)(struct path *, struct task_struct *, const struct proc_ns_operations *);

const struct cred *get_task_cred(struct task_struct *task)
{
    RESOLVE_FN(p_get_task_cred, "get_task_cred");
    return p_get_task_cred ? p_get_task_cred(task) : NULL;
}

void change_pid(struct task_struct *task, enum pid_type type, struct pid *pid)
{
    RESOLVE_FN(p_change_pid, "change_pid");
    if (p_change_pid)
        p_change_pid(task, type, pid);
}

struct user_struct *alloc_uid(kuid_t uid)
{
    RESOLVE_FN(p_alloc_uid, "alloc_uid");
    return p_alloc_uid ? p_alloc_uid(uid) : NULL;
}

void free_uid(struct user_struct *up)
{
    RESOLVE_FN(p_free_uid, "free_uid");
    if (p_free_uid)
        p_free_uid(up);
}

void *ns_get_path(struct path *path, struct task_struct *task, const struct proc_ns_operations *ns_ops)
{
    RESOLVE_FN(p_ns_get_path, "ns_get_path");
    return p_ns_get_path ? p_ns_get_path(path, task, ns_ops) : NULL;
}

/* ----------------------------------------------------- SELinux internals */

static int (*p_avc_has_perm)(u32, u32, u16, u32, struct common_audit_data *);

int avc_has_perm(u32 ssid, u32 tsid, u16 tclass, u32 requested, struct common_audit_data *auditdata)
{
    RESOLVE_FN(p_avc_has_perm, "avc_has_perm");
    return p_avc_has_perm ? p_avc_has_perm(ssid, tsid, tclass, requested, auditdata) : -ENOSYS;
}

/* ---------------------------------------------------------------- ext4 */

static void (*p_ext4_unregister_sysfs)(struct super_block *);

void ext4_unregister_sysfs(struct super_block *sb)
{
    RESOLVE_FN(p_ext4_unregister_sysfs, "ext4_unregister_sysfs");
    if (p_ext4_unregister_sysfs)
        p_ext4_unregister_sysfs(sb);
}

/* --------------------------------------------------------------- mount */

static long (*p_do_mount)(const char *, const char __user *, const char *, unsigned long, void *);
static long (*p_sys_umount)(char __user *, int);

int path_mount(const char *dev_name, struct path *path, const char *type_page, unsigned long flags, void *data_page)
{
    char *page, *name;
    mm_segment_t old_fs;
    long ret;

    RESOLVE_FN(p_do_mount, "do_mount");
    if (!p_do_mount)
        return -ENOSYS;

    page = (char *)__get_free_page(GFP_KERNEL);
    if (!page)
        return -ENOMEM;
    name = d_path(path, page, PAGE_SIZE);
    if (IS_ERR(name)) {
        ret = PTR_ERR(name);
        goto out;
    }

    old_fs = get_fs();
    set_fs(KERNEL_DS);
    ret = p_do_mount(dev_name, (const char __user *)name, type_page, flags, data_page);
    set_fs(old_fs);
out:
    free_page((unsigned long)page);
    return (int)ret;
}

int path_umount(struct path *path, int flags)
{
    char *page, *name;
    mm_segment_t old_fs;
    long ret;

    RESOLVE_FN(p_sys_umount, "sys_umount");
    if (!p_sys_umount)
        return -ENOSYS;

    page = (char *)__get_free_page(GFP_KERNEL);
    if (!page)
        return -ENOMEM;
    name = d_path(path, page, PAGE_SIZE);
    if (IS_ERR(name)) {
        ret = PTR_ERR(name);
        goto out;
    }

    old_fs = get_fs();
    set_fs(KERNEL_DS);
    ret = p_sys_umount((char __user *)name, flags);
    set_fs(old_fs);
out:
    free_page((unsigned long)page);
    return (int)ret;
}

/* --------------------------------------------------------------- seccomp */

static void (*p_put_seccomp_filter)(struct task_struct *);

void seccomp_filter_release(struct task_struct *tsk)
{
    RESOLVE_FN(p_put_seccomp_filter, "put_seccomp_filter");
    if (p_put_seccomp_filter)
        p_put_seccomp_filter(tsk);
}

/* ------------------------------------------------------ syscalls (4.14 names) */

static long (*p_sys_close)(unsigned int);
static long (*p_sys_setns)(int, int);
static long (*p_sys_unshare)(unsigned long);

long __arm64_sys_close(const struct pt_regs *regs)
{
    RESOLVE_FN(p_sys_close, "sys_close");
    return p_sys_close ? p_sys_close((unsigned int)regs->regs[0]) : -ENOSYS;
}

long __arm64_sys_setns(const struct pt_regs *regs)
{
    RESOLVE_FN(p_sys_setns, "sys_setns");
    return p_sys_setns ? p_sys_setns((int)regs->regs[0], (int)regs->regs[1]) : -ENOSYS;
}

long __arm64_sys_unshare(const struct pt_regs *regs)
{
    RESOLVE_FN(p_sys_unshare, "sys_unshare");
    return p_sys_unshare ? p_sys_unshare((unsigned long)regs->regs[0]) : -ENOSYS;
}

/* --------------------------------------------------------------- fixmap */

static void (*p_set_fixmap)(enum fixed_addresses, phys_addr_t, pgprot_t);

void __set_fixmap(enum fixed_addresses idx, phys_addr_t phys, pgprot_t prot)
{
    RESOLVE_FN(p_set_fixmap, "__set_fixmap");
    if (p_set_fixmap)
        p_set_fixmap(idx, phys, prot);
}

static void (*p_flush_dcache_area)(void *, size_t);

void __flush_dcache_area(void *addr, size_t len)
{
    RESOLVE_FN(p_flush_dcache_area, "__flush_dcache_area");
    if (p_flush_dcache_area)
        p_flush_dcache_area(addr, len);
}

/* ------------------------------------------------------ data symbols */

struct mm_struct *ksu_get_init_mm(void)
{
    static struct mm_struct *p;
    if (unlikely(!p))
        p = (void *)ksu_kln("init_mm");
    return p;
}

rwlock_t *ksu_get_tasklist_lock(void)
{
    static rwlock_t *p;
    if (unlikely(!p))
        p = (void *)ksu_kln("tasklist_lock");
    return p;
}

struct rw_semaphore *ksu_get_uts_sem(void)
{
    static struct rw_semaphore *p;
    if (unlikely(!p))
        p = (void *)ksu_kln("uts_sem");
    return p;
}

const struct proc_ns_operations *ksu_get_mntns_ops(void)
{
    static const struct proc_ns_operations *p;
    if (unlikely(!p))
        p = (void *)ksu_kln("mntns_operations");
    return p;
}

struct tracepoint *ksu_get_sys_enter_tp(void)
{
    static struct tracepoint *p;
    if (unlikely(!p))
        p = (void *)ksu_kln("__tracepoint_sys_enter");
    return p;
}

struct tracepoint *ksu_get_sys_exit_tp(void)
{
    static struct tracepoint *p;
    if (unlikely(!p))
        p = (void *)ksu_kln("__tracepoint_sys_exit");
    return p;
}
