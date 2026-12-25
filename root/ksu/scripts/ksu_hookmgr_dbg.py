p = "/home/commandprompt/k414-mod/ksu/hook/syscall_hook_manager.c"
s = open(p).read()
n = 0

def ins(anchor, text):
    global s, n
    if anchor in s and text not in s:
        s = s.replace(anchor, anchor + text, 1)
        n += 1

ins("    init_tp_probes();\n", '    ksu_dbg("H-a init_tp_probes\\n");\n')
ins("    ksu_mark_running_process();\n", '    ksu_dbg("H-b marked_running\\n");\n')
ins("    ret = ksu_tp_register_sys_enter(ksu_sys_enter_handler, NULL, INT_MIN);\n",
    '    ksu_dbg("H-c tp register ret=%d\\n", ret);\n')
ins("    sys_enter_registered = true;\n", '    ksu_dbg("H-d tp registered\\n");\n')
ins("    ksu_register_syscall_hook(__NR_faccessat, ksu_hook_faccessat);\n",
    '    ksu_dbg("H-1 hooks reg\\n");\n')
ins("    ksu_setuid_hook_init();\n", '    ksu_dbg("H-3 setuid_hook_init\\n");\n')
ins("    ksu_sucompat_init();\n", '    ksu_dbg("H-4 sucompat_init\\n");\n')

open(p, "w").write(s)
print("inserted:", n)
