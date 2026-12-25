import re

# ---- compat414.h additions -------------------------------------------------
p = "/mnt/h/解锁/Huawei.res/sukisu/ksu_compat414.h"
# (Windows path; handled by separate copy step in the shell script)

# ---- source patches -------------------------------------------------------
base = "/home/commandprompt/k414-mod/ksu/"

def patch(rel, pairs):
    path = base + rel
    s = open(path).read()
    n = 0
    for a, b in pairs:
        if a not in s:
            print("MISS", rel, ":", a[:60].replace("\n", "\\n"))
            continue
        s = s.replace(a, b)
        n += 1
    open(path, "w").write(s)
    print("patched", rel, n)

patch("hook/arm64/patch_memory.c",
      [("    struct mm_struct *mm = &init_mm;\n", "    struct mm_struct *mm = ksu_get_init_mm();\n")])

patch("supercall/dispatch.c",
      [("    write_lock_irq(&tasklist_lock);\n", "    write_lock_irq(ksu_get_tasklist_lock());\n"),
       ("    write_unlock_irq(&tasklist_lock);\n", "    write_unlock_irq(ksu_get_tasklist_lock());\n")])

patch("hook/tp_marker.c",
      [("read_lock(&tasklist_lock)", "read_lock(ksu_get_tasklist_lock())"),
       ("read_unlock(&tasklist_lock)", "read_unlock(ksu_get_tasklist_lock())")])

patch("feature/uts_spoof.c",
      [("down_write(&uts_sem);", "down_write(ksu_get_uts_sem());"),
       ("up_write(&uts_sem);", "up_write(ksu_get_uts_sem());")])

patch("infra/su_mount_ns.c",
      [("&mntns_operations)", "ksu_get_mntns_ops())")])

patch("hook/syscall_hook_manager.c",
      [("    enter = rcu_dereference(__tracepoint_sys_enter.funcs);\n",
        "    {\n        struct tracepoint *tp_enter = ksu_get_sys_enter_tp();\n"
        "        enter = tp_enter ? rcu_dereference(tp_enter->funcs) : NULL;\n    }\n"),
       ("!READ_ONCE(enter[1].func) && !rcu_access_pointer(__tracepoint_sys_exit.funcs)",
        "!READ_ONCE(enter[1].func) && !(ksu_get_sys_exit_tp() && rcu_access_pointer(ksu_get_sys_exit_tp()->funcs))"),
       ("if (tp != &__tracepoint_sys_enter && tp != &__tracepoint_sys_exit)",
        "if (tp != ksu_get_sys_enter_tp() && tp != ksu_get_sys_exit_tp())")])
