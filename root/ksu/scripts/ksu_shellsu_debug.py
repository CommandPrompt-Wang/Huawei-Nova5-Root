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

def init(s):
    # keep the module's sysfs kobject so parameters (allow_shell / ksu_dbg) stay accessible
    s = s.replace("    kobject_del(&THIS_MODULE->mkobj.kobj);\n",
                  "    /* keep sysfs kobject: allow_shell/ksu_dbg params need to stay accessible */\n", 1)
    # allow runtime toggling of allow_shell
    s = s.replace("module_param(allow_shell, bool, 0);",
                  "module_param(allow_shell, bool, 0644);", 1)
    return s

def shims(s):
    s = s.replace("char ksu_dbg_str[8192] = \"\";", "char ksu_dbg_str[32768] = \"\";")
    s = s.replace("static int ksu_log_budget = 150;", "static int ksu_log_budget = 3000;")
    return s

def sucompat(s):
    anchor = "    if (execveat && ((int)PT_REGS_SYSCALL_PARM1(regs) != AT_FDCWD || (int)PT_REGS_PARM5(regs) != 0))\n        goto do_orig_execve;\n"
    add = ("    if (current->pid == current->tgid)\n"
           "        ksu_log(\"SUCOM pid=%d uid=%d allow=%d execveat=%d\\n\", current->pid,\n"
           "                current_uid().val,\n"
           "                (int)ksu_is_allow_uid_for_current(current_uid().val), (int)execveat);\n")
    if "SUCOM pid=" not in s and anchor in s:
        s = s.replace(anchor, anchor + add, 1)
    anchor2 = "    pr_info(\"sys_execve su found\\n\");\n"
    if "SUCOM su found" not in s and anchor2 in s:
        s = s.replace(anchor2, anchor2 + "    ksu_log(\"SUCOM su found pid=%d\\n\", current->pid);\n", 1)
    anchor3 = "    if (IS_ERR(ksud_file)) {\n"
    if "SUCOM ksud open" not in s and anchor3 in s:
        s = s.replace(anchor3,
                      "    ksu_log(\"SUCOM ksud open err=%ld\\n\", IS_ERR(ksud_file) ? PTR_ERR(ksud_file) : 0);\n"
                      + anchor3, 1)
    return s

patch("core/init.c", init)
patch("shims414.c", shims)
patch("feature/sucompat.c", sucompat)
print("done")
