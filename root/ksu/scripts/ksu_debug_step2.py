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

# ---------- compat414.h: declare ksu_log ----------
def compat(s):
    if "void ksu_log(" not in s:
        s = s.replace("void ksu_dbg(const char *fmt, ...);",
                      "void ksu_dbg(const char *fmt, ...);\nvoid ksu_log(const char *fmt, ...);")
    return s

# ---------- shims414.c: memory-only logger + workqueue flush ----------
def shims(s):
    if "ksu_debug_step2" in s:
        return s
    s = s.replace("#include <linux/version.h>\n",
                  "#include <linux/version.h>\n#include <linux/workqueue.h>\n", 1)
    anchor = 'module_param_string(ksu_dbg, ksu_dbg_str, sizeof(ksu_dbg_str), 0444);\n'
    add = '''
/* ksu_debug_step2: memory-only logging usable from atomic (syscall tracepoint)
 * context, flushed to a regular file by a workqueue so `adb pull` can read it
 * even when execve is broken. */
static DEFINE_SPINLOCK(ksu_log_lock);
static int ksu_log_budget = 150;
static void ksu_log_flush_fn(struct work_struct *work);
static DECLARE_WORK(ksu_log_flush_work, ksu_log_flush_fn);

void ksu_log(const char *fmt, ...)
{
    char buf[200];
    va_list args;
    int len;
    unsigned long flags;

    if (READ_ONCE(ksu_log_budget) <= 0)
        return;
    va_start(args, fmt);
    len = vsnprintf(buf, sizeof(buf), fmt, args);
    va_end(args);
    if (len <= 0)
        return;
    spin_lock_irqsave(&ksu_log_lock, flags);
    if (ksu_log_budget > 0) {
        ksu_log_budget--;
        strlcat(ksu_dbg_str, buf, sizeof(ksu_dbg_str));
        schedule_work(&ksu_log_flush_work);
    }
    spin_unlock_irqrestore(&ksu_log_lock, flags);
}

static void ksu_log_flush_fn(struct work_struct *work)
{
    char *buf;
    unsigned long flags;
    int len;

    buf = kmalloc(8192, GFP_KERNEL);
    if (!buf)
        return;
    spin_lock_irqsave(&ksu_log_lock, flags);
    len = strnlen(ksu_dbg_str, sizeof(ksu_dbg_str) - 1);
    memcpy(buf, ksu_dbg_str, len);
    spin_unlock_irqrestore(&ksu_log_lock, flags);
    buf[len] = 0;
    if (len > 0) {
        struct file *f = filp_open("/data/local/tmp/ksu_dbg_work.log",
                                   O_WRONLY | O_CREAT | O_TRUNC, 0666);
        if (!IS_ERR(f)) {
            kernel_write(f, buf, (size_t)len, &f->f_pos);
            filp_close(f, NULL);
        }
    }
    kfree(buf);
}
'''
    if "ksu_log_flush_fn" not in s:
        s = s.replace(anchor, anchor + add, 1)
    # log the original-syscall call result for the interesting nrs
    old = '''    fn = (ksu_sysfn_t)READ_ONCE(ksu_syscall_table[nr]);
    return fn(regs->regs[0], regs->regs[1], regs->regs[2],
              regs->regs[3], regs->regs[4], regs->regs[5]);
}'''
    new = '''    fn = (ksu_sysfn_t)READ_ONCE(ksu_syscall_table[nr]);
    {
        long ret = fn(regs->regs[0], regs->regs[1], regs->regs[2],
                      regs->regs[3], regs->regs[4], regs->regs[5]);
        if (nr == __NR_execve || nr == __NR_execveat || nr == __NR_reboot ||
            nr == __NR_setresuid || nr == __NR_newfstatat || nr == __NR_faccessat)
            ksu_log("SC nr=%d fn=%px ret=%ld\\n", nr, (void *)fn, ret);
        return ret;
    }
}'''
    if old in s:
        s = s.replace(old, new, 1)
    return s

# ---------- syscall_hook_manager.c ----------
def mgr(s):
    # re-enable the 5 hooks
    for nr in ["setresuid", "execve", "execveat", "newfstatat", "faccessat"]:
        s = s.replace("    // ksu_register_syscall_hook(__NR_%s," % nr,
                      "    ksu_register_syscall_hook(__NR_%s," % nr, 1)
    # log via ksu_log, limited to the interesting syscalls
    s = s.replace('ksu_dbg("SE id=%d marked=%d dn=%d has=%d\\n"',
                  'ksu_log("SE id=%d marked=%d dn=%d has=%d\\n"')
    # restrict to the 4 nrs to limit noise
    s = s.replace("    if (id == __NR_reboot || id == __NR_execve || id == __NR_execveat ||\n"
                  "        id == __NR_setresuid || id == __NR_newfstatat || id == __NR_faccessat)\n",
                  "    if (id == __NR_reboot || id == __NR_execve || id == __NR_execveat ||\n"
                  "        id == __NR_setresuid)\n")
    if "ksu_dbg_restore_work" not in s:
        s = s.replace('#include "hook/syscall_event_bridge.h"\n',
                      '#include "hook/syscall_event_bridge.h"\n#include <linux/workqueue.h>\n', 1)
        anchor = 'void __init ksu_syscall_hook_manager_init(void)\n{'
        add = '''/* ksu_debug_step2: after 90s disable the 5 sucompat hooks so a broken
 * execve cannot lock us out forever; reboot hook stays. */
static void ksu_dbg_restore_work_fn(struct work_struct *work)
{
    ksu_unregister_syscall_hook(__NR_execve);
    ksu_unregister_syscall_hook(__NR_execveat);
    ksu_unregister_syscall_hook(__NR_setresuid);
    ksu_unregister_syscall_hook(__NR_newfstatat);
    ksu_unregister_syscall_hook(__NR_faccessat);
    ksu_log("AUTO-RESTORE sucompat hooks disabled\\n");
}
static DECLARE_DELAYED_WORK(ksu_dbg_restore_work, ksu_dbg_restore_work_fn);

'''
        s = s.replace(anchor, add + anchor, 1)
        # schedule at end of init
        old_tail = '    ksu_sucompat_init();\n    ksu_dbg("H-4 sucompat_init\\n");\n}'
        new_tail = ('    ksu_sucompat_init();\n    ksu_dbg("H-4 sucompat_init\\n");\n'
                    '    schedule_delayed_work(&ksu_dbg_restore_work, msecs_to_jiffies(90000));\n'
                    '    ksu_log("AUTO-RESTORE armed 90s\\n");\n}')
        if old_tail in s:
            s = s.replace(old_tail, new_tail, 1)
    return s

# ---------- arm64 syscall_hook.c ----------
def hook(s):
    s = s.replace('ksu_dbg("DISP scno=%d x8=%d dn=%d\\n"', 'ksu_log("DISP scno=%d x8=%d dn=%d\\n"')
    old = '''    if (likely(orig_nr >= 0 && orig_nr < __NR_syscalls)) {
        ksu_syscall_hook_fn fn = READ_ONCE(syscall_hooks[orig_nr]);
        if (likely(fn))
            return fn(orig_nr, regs);
    }

    return -ENOSYS;'''
    new = '''    ksu_log("DISP orig=%d dn=%d\\n", orig_nr, ksu_dispatcher_nr);
    if (likely(orig_nr >= 0 && orig_nr < __NR_syscalls)) {
        ksu_syscall_hook_fn fn = READ_ONCE(syscall_hooks[orig_nr]);
        if (likely(fn)) {
            long ret = fn(orig_nr, regs);
            ksu_log("DISP ret=%ld\\n", ret);
            return ret;
        }
    }

    ksu_log("DISP ENOSYS no-hook\\n");
    return -ENOSYS;'''
    if old in s:
        s = s.replace(old, new, 1)
    return s

# ---------- syscall_event_bridge.c: log execve hook entry ----------
def bridge(s):
    anchor = 'static long __nocfi ksu_hook_execve_common(int orig_nr, const struct pt_regs *regs, bool execveat)\n{\n'
    add = '    ksu_log("EXEC pid=%d orig=%d execveat=%d parm0=%px\\n", current->pid, orig_nr, (int)execveat, (void *)PT_REGS_SYSCALL_PARM1(regs));\n'
    if add not in s and anchor in s:
        s = s.replace(anchor, anchor + add, 1)
    return s

patch("compat414.h", compat)
patch("shims414.c", shims)
patch("hook/syscall_hook_manager.c", mgr)
patch("hook/arm64/syscall_hook.c", hook)
patch("hook/syscall_event_bridge.c", bridge)
print("done step2")
