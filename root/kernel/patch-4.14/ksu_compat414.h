#ifndef KSU_COMPAT414_H
#define KSU_COMPAT414_H
#include <linux/version.h>
#include <linux/kernel.h>
#include <linux/types.h>
#include <linux/sched.h>
#include <linux/sched/task.h>
#include <linux/uaccess.h>
#include <linux/string.h>

#ifndef strscpy_pad
#define strscpy_pad(d, s, n) strscpy(d, s, n)
#endif
#ifndef kvcalloc
#define kvcalloc(n, size, gfp) kvzalloc((size_t)(n) * (size), gfp)
#endif

#ifndef MODULE_IMPORT_NS
#define MODULE_IMPORT_NS(ns)
#endif

#if defined(__aarch64__)
#ifndef syscall_fn_t
typedef long (*syscall_fn_t)(const struct pt_regs *);
#endif
#endif

#ifndef fallthrough
#define fallthrough __attribute__((__fallthrough__))
#endif
#ifndef TWA_RESUME
#define TWA_RESUME true
#endif

#ifndef strncpy_from_user_nofault
#define strncpy_from_user_nofault(d, s, n) strncpy_from_user(d, s, n)
#endif

#ifndef copy_to_kernel_nofault
#define copy_to_kernel_nofault(dst, src, size) probe_kernel_write(dst, src, size)
#endif
#ifndef copy_from_user_nofault
#define copy_from_user_nofault(dst, src, size) probe_kernel_read(dst, src, size)
#endif
#ifndef copy_to_user_nofault
#define copy_to_user_nofault(dst, src, size) probe_kernel_write(dst, src, size)
#endif
#ifndef __flush_icache_range
#define __flush_icache_range(start, end) flush_icache_range(start, end)
#endif
#ifndef __pte_to_phys
#define __pte_to_phys(pte) (pte_val(pte) & PAGE_MASK)
#endif

#include <linux/spinlock.h>
struct mm_struct;
struct rw_semaphore;
struct proc_ns_operations;
struct tracepoint;
struct mm_struct *ksu_get_init_mm(void);
rwlock_t *ksu_get_tasklist_lock(void);
struct rw_semaphore *ksu_get_uts_sem(void);
const struct proc_ns_operations *ksu_get_mntns_ops(void);
struct tracepoint *ksu_get_sys_enter_tp(void);
struct tracepoint *ksu_get_sys_exit_tp(void);

#ifndef selinux_cred
#define selinux_cred(cred) ((struct task_security_struct *)((cred)->security))
#endif
#ifndef selinux_inode
#define selinux_inode(inode) ((struct inode_security_struct *)((inode)->i_security))
#endif

#ifndef __poll_t
typedef unsigned int __poll_t;
#endif
#ifndef EPOLLIN
#define EPOLLIN 0x00000001
#define EPOLLPRI 0x00000002
#define EPOLLOUT 0x00000004
#define EPOLLERR 0x00000008
#define EPOLLHUP 0x00000010
#define EPOLLNVAL 0x00000020
#define EPOLLRDNORM 0x00000040
#define EPOLLRDBAND 0x00000080
#define EPOLLWRNORM 0x00000100
#define EPOLLWRBAND 0x00000200
#define EPOLLMSG 0x00000400
#define EPOLLRDHUP 0x00002000
#endif
#endif
