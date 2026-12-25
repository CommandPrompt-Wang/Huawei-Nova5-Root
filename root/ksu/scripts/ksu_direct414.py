import os

ROOT = "/home/commandprompt/k414-mod/ksu"

def patch(rel, fn):
    p = os.path.join(ROOT, rel)
    s = open(p).read()
    ns = fn(s)
    if ns != s:
        open(p, "w").write(ns)
        print("patched", rel)
    else:
        print("NO CHANGE", rel)

# ---------- syscall_hook.h ----------
def hdr(s):
    if "ksu_get_syscall_original" not in s:
        s = s.replace("void ksu_syscall_hook_init(void);",
                      "syscall_fn_t ksu_get_syscall_original(int nr);\n\n"
                      "void ksu_install_414_direct_hooks(void);\n"
                      "void ksu_uninstall_414_direct_hooks(void);\n\n"
                      "void ksu_syscall_hook_init(void);")
    return s

# ---------- arm64/syscall_hook.c ----------
def hook(s):
    if "ksu_414_execve_direct" in s:
        return s
    # includes
    s = s.replace('#include "klog.h" // IWYU pragma: keep\n',
                  '#include "klog.h" // IWYU pragma: keep\n'
                  '#include <linux/string.h>\n'
                  '#include "hook/tp_marker.h"\n'
                  '#include "hook/syscall_event_bridge.h"\n', 1)
    # insert after ksu_has_syscall_hook definition (before ksu_syscall_hook_init)
    anchor = 'void __init ksu_syscall_hook_init(void)\n'
    add = '''/* ---- 4.14 direct syscall-table hooks ----
 * sys_call_table entries on 4.14 take the user arguments in x0..x5, so each
 * hooked syscall gets a small ABI wrapper. No tracepoint/dispatcher needed.
 */
syscall_fn_t ksu_get_syscall_original(int nr)
{
    int i;
    syscall_fn_t orig = NULL;

    if (!ksu_syscall_table || nr < 0 || nr >= __NR_syscalls)
        return NULL;
    for (i = 0; i < READ_ONCE(hooked_count); i++) {
        if (READ_ONCE(hooked_entries[i].nr) == nr) {
            orig = READ_ONCE(hooked_entries[i].orig);
            break;
        }
    }
    return orig ? orig : READ_ONCE(ksu_syscall_table[nr]);
}

static long __nocfi ksu_414_execve_direct(const char __user *filename,
        const char __user *const __user *argv,
        const char __user *const __user *envp)
{
    struct pt_regs regs;
    memset(&regs, 0, sizeof(regs));
    regs.regs[0] = (unsigned long)filename;
    regs.regs[1] = (unsigned long)argv;
    regs.regs[2] = (unsigned long)envp;
    regs.regs[8] = __NR_execve;
    regs.syscallno = __NR_execve;
    return ksu_hook_execve(__NR_execve, &regs);
}

static long __nocfi ksu_414_execveat_direct(int dfd, const char __user *filename,
        const char __user *const __user *argv,
        const char __user *const __user *envp, int flags)
{
    struct pt_regs regs;
    memset(&regs, 0, sizeof(regs));
    regs.regs[0] = (unsigned long)(long)dfd;
    regs.regs[1] = (unsigned long)filename;
    regs.regs[2] = (unsigned long)argv;
    regs.regs[3] = (unsigned long)envp;
    regs.regs[4] = (unsigned long)(long)flags;
    regs.regs[8] = __NR_execveat;
    regs.syscallno = __NR_execveat;
    return ksu_hook_execveat(__NR_execveat, &regs);
}

static long __nocfi ksu_414_setresuid_direct(unsigned int ruid,
        unsigned int euid, unsigned int suid)
{
    struct pt_regs regs;
    memset(&regs, 0, sizeof(regs));
    regs.regs[0] = ruid;
    regs.regs[1] = euid;
    regs.regs[2] = suid;
    regs.regs[8] = __NR_setresuid;
    regs.syscallno = __NR_setresuid;
    return ksu_hook_setresuid(__NR_setresuid, &regs);
}

static long __nocfi ksu_414_newfstatat_direct(int dfd, const char __user *filename,
        void *statbuf, int flag)
{
    struct pt_regs regs;
    memset(&regs, 0, sizeof(regs));
    regs.regs[0] = (unsigned long)(long)dfd;
    regs.regs[1] = (unsigned long)filename;
    regs.regs[2] = (unsigned long)statbuf;
    regs.regs[3] = (unsigned long)(long)flag;
    regs.regs[8] = __NR_newfstatat;
    regs.syscallno = __NR_newfstatat;
    return ksu_hook_newfstatat(__NR_newfstatat, &regs);
}

static long __nocfi ksu_414_faccessat_direct(int dfd, const char __user *filename,
        int mode)
{
    struct pt_regs regs;
    memset(&regs, 0, sizeof(regs));
    regs.regs[0] = (unsigned long)(long)dfd;
    regs.regs[1] = (unsigned long)filename;
    regs.regs[2] = (unsigned long)(long)mode;
    regs.regs[8] = __NR_faccessat;
    regs.syscallno = __NR_faccessat;
    return ksu_hook_faccessat(__NR_faccessat, &regs);
}

void __init ksu_install_414_direct_hooks(void)
{
    ksu_syscall_table_hook(__NR_setresuid, (syscall_fn_t)ksu_414_setresuid_direct, NULL);
    ksu_syscall_table_hook(__NR_execve, (syscall_fn_t)ksu_414_execve_direct, NULL);
    ksu_syscall_table_hook(__NR_execveat, (syscall_fn_t)ksu_414_execveat_direct, NULL);
    ksu_syscall_table_hook(__NR_newfstatat, (syscall_fn_t)ksu_414_newfstatat_direct, NULL);
    ksu_syscall_table_hook(__NR_faccessat, (syscall_fn_t)ksu_414_faccessat_direct, NULL);
    pr_info("ksu: 4.14 direct syscall hooks installed\\n");
}

void __exit ksu_uninstall_414_direct_hooks(void)
{
    ksu_syscall_table_unhook(__NR_setresuid);
    ksu_syscall_table_unhook(__NR_execve);
    ksu_syscall_table_unhook(__NR_execveat);
    ksu_syscall_table_unhook(__NR_newfstatat);
    ksu_syscall_table_unhook(__NR_faccessat);
}

'''
    if anchor in s and "ksu_install_414_direct_hooks" not in s:
        s = s.replace(anchor, add + anchor, 1)
    return s

# ---------- shims414.c ----------
def shims(s):
    # use saved original so direct table hooks don't recurse
    if "ksu_get_syscall_original" not in s:
        s = s.replace("    fn = (ksu_sysfn_t)READ_ONCE(ksu_syscall_table[nr]);\n",
                      "    fn = (ksu_sysfn_t)ksu_get_syscall_original(nr);\n", 1)
    # workqueue flush: write with ksu_cred so SELinux permits it
    if '#include "ksu.h"' not in s:
        s = s.replace('#include "hook/syscall_hook.h"\n',
                      '#include "hook/syscall_hook.h"\n#include "ksu.h"\n', 1)
    old = '''    if (len > 0) {
        struct file *f = filp_open("/data/local/tmp/ksu_dbg_work.log",
                                   O_WRONLY | O_CREAT | O_TRUNC, 0666);
        if (!IS_ERR(f)) {
            kernel_write(f, buf, (size_t)len, &f->f_pos);
            filp_close(f, NULL);
        }
    }'''
    new = '''    if (len > 0) {
        const struct cred *old_cred = NULL;
        struct file *f;
        if (ksu_cred)
            old_cred = override_creds(ksu_cred);
        f = filp_open("/data/local/tmp/ksu_dbg_work.log",
                      O_WRONLY | O_CREAT | O_TRUNC, 0666);
        if (!IS_ERR(f)) {
            kernel_write(f, buf, (size_t)len, &f->f_pos);
            filp_close(f, NULL);
        }
        if (old_cred)
            revert_creds(old_cred);
    }'''
    if old in s:
        s = s.replace(old, new, 1)
    return s

# ---------- syscall_hook_manager.c ----------
def mgr(s):
    old = '''    // Register syscall hooks via dispatcher
    ksu_register_syscall_hook(__NR_setresuid, ksu_hook_setresuid);
    ksu_register_syscall_hook(__NR_execve, ksu_hook_execve);
    ksu_register_syscall_hook(__NR_execveat, ksu_hook_execveat);
    ksu_register_syscall_hook(__NR_newfstatat, ksu_hook_newfstatat);
    ksu_register_syscall_hook(__NR_faccessat, ksu_hook_faccessat);
    ksu_dbg("H-1 hooks reg\\n");

#if defined(CONFIG_HAVE_SYSCALL_TRACEPOINTS) && defined(CONFIG_TRACEPOINTS)
    ksu_register_sys_enter();
#endif
'''
    new = '''    /* 4.14: patch sys_call_table directly with user-arg ABI wrappers.
     * The sys_enter tracepoint/dispatcher path is not registered (it returned
     * ENOSYS for redirected syscalls on this kernel). */
    ksu_install_414_direct_hooks();
    ksu_dbg("H-1 direct hooks installed\\n");

    /* Still mark the currently-running processes (the tracepoint path used to
     * do this).  New children inherit the TIF mark across fork. */
    ksu_mark_running_process();
    ksu_dbg("H-2 running processes marked\\n");
'''
    s = s.replace(old, new, 1)
    # exit: replace unregister API with direct unhook
    old_exit = '''    ksu_unregister_syscall_hook(__NR_setresuid);
    ksu_unregister_syscall_hook(__NR_execve);
    ksu_unregister_syscall_hook(__NR_execveat);
    ksu_unregister_syscall_hook(__NR_newfstatat);
    ksu_unregister_syscall_hook(__NR_faccessat);
'''
    new_exit = '    ksu_uninstall_414_direct_hooks();\n'
    s = s.replace(old_exit, new_exit, 1)
    # drop the 90s auto-restore (it was only for the broken dispatcher path)
    s = s.replace('    schedule_delayed_work(&ksu_dbg_restore_work, msecs_to_jiffies(90000));\n', '')
    return s

# ---------- supercall.c: direct reboot wrapper ----------
def super(s):
    if "ksu_reboot_414_direct" in s:
        return s
    anchor = '''    return ksu_syscall_table ? ksu_syscall_call(orig_nr, regs) : -ENOSYS;
}
#endif
'''
    add = '''    return ksu_syscall_table ? ksu_syscall_call(orig_nr, regs) : -ENOSYS;
}

/* 4.14 arm64: sys_call_table entries take user arguments (x0..x3). */
static long __nocfi ksu_reboot_414_direct(int magic1, int magic2,
                                          unsigned int cmd, void *arg)
{
    struct pt_regs regs;
    memset(&regs, 0, sizeof(regs));
    regs.regs[0] = (unsigned long)(long)magic1;
    regs.regs[1] = (unsigned long)(long)magic2;
    regs.regs[2] = cmd;
    regs.regs[3] = (unsigned long)arg;
    return ksu_reboot_hook(__NR_reboot, &regs);
}
#endif
'''
    if anchor in s:
        s = s.replace(anchor, add, 1)
    s = s.replace("    ksu_register_syscall_hook(__NR_reboot, ksu_reboot_hook);\n",
                  "    ksu_syscall_table_hook(__NR_reboot, (syscall_fn_t)ksu_reboot_414_direct, NULL);\n", 1)
    s = s.replace("    ksu_unregister_syscall_hook(__NR_reboot);\n",
                  "    ksu_syscall_table_unhook(__NR_reboot);\n", 1)
    return s

patch("hook/syscall_hook.h", hdr)
patch("hook/arm64/syscall_hook.c", hook)
patch("shims414.c", shims)
patch("hook/syscall_hook_manager.c", mgr)
patch("supercall/supercall.c", super)
print("done direct414")
