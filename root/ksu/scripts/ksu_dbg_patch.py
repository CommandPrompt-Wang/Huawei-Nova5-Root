base = "/home/commandprompt/k414-mod/ksu/"

def patch(rel, pairs):
    p = base + rel
    s = open(p).read()
    n = 0
    for a, b in pairs:
        if a not in s:
            print("MISS", rel, a[:50].replace("\n", "\\n"))
            continue
        s = s.replace(a, b, 1)
        n += 1
    open(p, "w").write(s)
    print("patched", rel, n)

patch("core/init.c", [("int __init kernelsu_init(void)\n{\n    int ret;\n",
                       "int __init kernelsu_init(void)\n{\n    int ret;\n\n    ksu_dbg(\"init start\\n\");\n")])

patch("hook/arm64/syscall_hook.c", [
    ("    pr_info(\"sys_call_table=0x%lx\", (unsigned long)ksu_syscall_table);\n",
     "    pr_info(\"sys_call_table=0x%lx\", (unsigned long)ksu_syscall_table);\n"
     "    ksu_dbg(\"sys_call_table=%px\\n\", ksu_syscall_table);\n"),
    ("    pr_info(\"patch syscall %d, 0x%lx -> 0x%lx\\n\", nr, (unsigned long)READ_ONCE(ksu_syscall_table[nr]),\n"
     "            (unsigned long)fn);\n",
     "    pr_info(\"patch syscall %d, 0x%lx -> 0x%lx\\n\", nr, (unsigned long)READ_ONCE(ksu_syscall_table[nr]),\n"
     "            (unsigned long)fn);\n"
     "    ksu_dbg(\"patch nr=%d cur=%px new=%px\\n\", nr, (void *)READ_ONCE(ksu_syscall_table[nr]), (void *)fn);\n"),
    ("    if (ksu_patch_text(&ksu_syscall_table[nr], &fn, sizeof(fn), KSU_PATCH_TEXT_FLUSH_DCACHE)) {\n"
     "        pr_err(\"patch syscall %d failed\\n\", nr);\n",
     "    if (ksu_patch_text(&ksu_syscall_table[nr], &fn, sizeof(fn), KSU_PATCH_TEXT_FLUSH_DCACHE)) {\n"
     "        ksu_dbg(\"patch nr=%d FAILED\\n\", nr);\n"
     "        pr_err(\"patch syscall %d failed\\n\", nr);\n"),
])

patch("supercall/supercall.c", [
    ("    (void)rc;\n    ksu_syscall_table_hook(__NR_reboot, ksu_reboot_syscall, &ksu_reboot_orig);\n",
     "    (void)rc;\n    ksu_syscall_table_hook(__NR_reboot, ksu_reboot_syscall, &ksu_reboot_orig);\n"
     "    ksu_dbg(\"reboot hook done table=%px nr=%d\\n\", ksu_syscall_table, __NR_reboot);\n"),
])
