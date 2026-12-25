p = "/home/commandprompt/k414-mod/ksu/supercall/supercall.c"
s = open(p).read()

old_sig = """static syscall_fn_t ksu_reboot_orig;

static long ksu_reboot_syscall(const struct pt_regs *regs)
{
    int magic1 = (int)regs->regs[0];
    int magic2 = (int)regs->regs[1];
"""
new_sig = """static long ksu_reboot_hook(int orig_nr, const struct pt_regs *regs)
{
    int magic1 = (int)PT_REGS_SYSCALL_PARM1(regs);
    int magic2 = (int)PT_REGS_PARM2(regs);
"""
if old_sig in s:
    s = s.replace(old_sig, new_sig, 1)
    s = s.replace("    return ksu_reboot_orig ? ksu_reboot_orig(regs) : -ENOSYS;\n",
                  "    return ksu_syscall_table ? ksu_syscall_table[orig_nr](regs) : -ENOSYS;\n", 1)
    print("hook converted")
else:
    print("hook sig MISS")

old_call = "    ksu_syscall_table_hook(__NR_reboot, ksu_reboot_syscall, &ksu_reboot_orig);\n"
new_call = "    ksu_register_syscall_hook(__NR_reboot, ksu_reboot_hook);\n"
if old_call in s:
    s = s.replace(old_call, new_call, 1)
    print("init call replaced")
else:
    print("init call MISS")

old_un = "    ksu_syscall_table_unhook(__NR_reboot);\n"
new_un = "    ksu_unregister_syscall_hook(__NR_reboot);\n"
if old_un in s:
    s = s.replace(old_un, new_un, 1)
    print("exit call replaced")
else:
    print("exit call MISS")

open(p, "w").write(s)

# sys_enter handler: redirect reboot even for unmarked tasks
p2 = "/home/commandprompt/k414-mod/ksu/hook/syscall_hook_manager.c"
t = open(p2).read()
old_chk = "    if (!ksu_task_marked(current))\n        return;\n"
new_chk = "    if (!ksu_task_marked(current) && id != __NR_reboot)\n        return;\n"
if old_chk in t:
    t = t.replace(old_chk, new_chk, 1)
    open(p2, "w").write(t)
    print("sys_enter handler patched")
else:
    print("sys_enter check MISS")
