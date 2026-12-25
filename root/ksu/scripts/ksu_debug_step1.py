import os, shutil, time

ROOT = "/home/commandprompt/k414-mod/ksu"
BAK = os.path.join(ROOT, "_bak_step1")
os.makedirs(BAK, exist_ok=True)

def backup(rel):
    src = os.path.join(ROOT, rel)
    dst = os.path.join(BAK, rel.replace("/", "__"))
    if not os.path.exists(dst):
        shutil.copy2(src, dst)

def patch(rel, fn):
    backup(rel)
    p = os.path.join(ROOT, rel)
    s = open(p).read()
    ns = fn(s)
    if ns != s:
        open(p, "w").write(ns)
        print("patched", rel)
    else:
        print("NO CHANGE", rel)

def no_sucompat_hooks(s):
    # Comment out the 5 sucompat hook registrations inside ksu_syscall_hook_manager_init.
    pairs = [
        ("    ksu_register_syscall_hook(__NR_setresuid, ksu_hook_setresuid);\n",
         "    // ksu_register_syscall_hook(__NR_setresuid, ksu_hook_setresuid);\n"),
        ("    ksu_register_syscall_hook(__NR_execve, ksu_hook_execve);\n",
         "    // ksu_register_syscall_hook(__NR_execve, ksu_hook_execve);\n"),
        ("    ksu_register_syscall_hook(__NR_execveat, ksu_hook_execveat);\n",
         "    // ksu_register_syscall_hook(__NR_execveat, ksu_hook_execveat);\n"),
        ("    ksu_register_syscall_hook(__NR_newfstatat, ksu_hook_newfstatat);\n",
         "    // ksu_register_syscall_hook(__NR_newfstatat, ksu_hook_newfstatat);\n"),
        ("    ksu_register_syscall_hook(__NR_faccessat, ksu_hook_faccessat);\n",
         "    // ksu_register_syscall_hook(__NR_faccessat, ksu_hook_faccessat);\n"),
    ]
    for a, b in pairs:
        s = s.replace(a, b, 1)
    return s

def add_trace_dbg(s):
    anchor = "    if (ksu_dispatcher_nr < 0)\n        return;\n"
    ins = ("    if (id == __NR_reboot || id == __NR_execve || id == __NR_execveat ||\n"
           "        id == __NR_setresuid || id == __NR_newfstatat || id == __NR_faccessat)\n"
           "        ksu_dbg(\"SE id=%d marked=%d dn=%d has=%d\\n\", (int)id,\n"
           "                ksu_task_marked(current), ksu_dispatcher_nr, ksu_has_syscall_hook(id));\n")
    if "SE id=%d" not in s and anchor in s:
        s = s.replace(anchor, anchor + ins, 1)
    return s

def add_disp_dbg(s):
    anchor = "    struct pt_regs *regs = task_pt_regs(current);\n    int orig_nr;\n"
    ins = ("    struct pt_regs *regs = task_pt_regs(current);\n    int orig_nr;\n\n"
           "    ksu_dbg(\"DISP scno=%d x8=%d dn=%d\\n\", regs->syscallno,\n"
           "            (int)PT_REGS_ORIG_SYSCALL(regs), ksu_dispatcher_nr);\n")
    if "DISP scno" not in s and anchor in s:
        s = s.replace(anchor, ins, 1)
    return s

def big_dbg(s):
    return s.replace("char ksu_dbg_str[1024] = \"\";", "char ksu_dbg_str[8192] = \"\";")

patch("hook/syscall_hook_manager.c", lambda s: add_trace_dbg(no_sucompat_hooks(s)))
patch("hook/arm64/syscall_hook.c", add_disp_dbg)
patch("shims414.c", big_dbg)
print("done")
