p = "/home/commandprompt/k414-mod/ksu/supercall/supercall.c"
s = open(p).read()
n = 0

def rep(a, b):
    global s, n
    if a not in s:
        print("MISS:", a[:70].replace("\n", "\\n"))
        return
    s = s.replace(a, b, 1)
    n += 1

rep('#include "klog.h" // IWYU pragma: keep\n',
    '#include "klog.h" // IWYU pragma: keep\n#include "hook/syscall_hook.h"\n#include <asm/ptrace.h>\n')

rep("static struct kprobe reboot_kp = {",
    """#if !defined(CONFIG_KPROBES)
static syscall_fn_t ksu_reboot_orig;

static long ksu_reboot_syscall(const struct pt_regs *regs)
{
    int magic1 = (int)regs->regs[0];
    int magic2 = (int)regs->regs[1];

    if (magic1 == (int)KSU_INSTALL_MAGIC1 && magic2 == (int)KSU_INSTALL_MAGIC2) {
        struct ksu_install_fd_tw *tw;
        unsigned long arg4 = regs->regs[3];

        tw = kzalloc(sizeof(*tw), GFP_ATOMIC);
        if (!tw)
            return 0;

        tw->outp = (int __user *)arg4;
        tw->cb.func = ksu_install_fd_tw_func;

        if (task_work_add(current, &tw->cb, TWA_RESUME)) {
            kfree(tw);
            pr_warn("install fd add task_work failed\\n");
        }
        return 0;
    }

    return ksu_reboot_orig ? ksu_reboot_orig(regs) : -ENOSYS;
}
#endif

static struct kprobe reboot_kp = {""")

rep("""    rc = register_kprobe(&reboot_kp);
    if (rc) {
        pr_err("reboot kprobe failed: %d\\n", rc);
    } else {
        pr_info("reboot kprobe registered successfully\\n");
    }
""",
    """#if defined(CONFIG_KPROBES)
    rc = register_kprobe(&reboot_kp);
    if (rc) {
        pr_err("reboot kprobe failed: %d\\n", rc);
    } else {
        pr_info("reboot kprobe registered successfully\\n");
    }
#else
    (void)rc;
    ksu_syscall_table_hook(__NR_reboot, ksu_reboot_syscall, &ksu_reboot_orig);
    pr_info("supercall: reboot syscall table hook installed\\n");
#endif
""")

rep("""    unregister_kprobe(&reboot_kp);
    ksu_supercall_cleanup_state();
""",
    """#if defined(CONFIG_KPROBES)
    unregister_kprobe(&reboot_kp);
#else
    ksu_syscall_table_unhook(__NR_reboot);
#endif
    ksu_supercall_cleanup_state();
""")

print("replacements:", n)
open(p, "w").write(s)
