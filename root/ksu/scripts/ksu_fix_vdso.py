p = "/home/commandprompt/k414-mod/ksu/extension/cpu_spoof.c"
s = open(p).read()
n = 0

def rep(a, b):
    global s, n
    if a not in s:
        print("MISS:", a[:50].replace("\n", "\\n"))
        return
    s = s.replace(a, b, 1)
    n += 1

rep("#include <vdso/datapage.h>\n#include <vdso/clocksource.h>\n",
    "#if LINUX_VERSION_CODE >= KERNEL_VERSION(5, 0, 0)\n"
    "#include <vdso/datapage.h>\n#include <vdso/clocksource.h>\n#endif\n")

rep("#else\n                struct vdso_data **vdso_data_ptr =\n",
    "#elif LINUX_VERSION_CODE >= KERNEL_VERSION(5, 0, 0)\n                struct vdso_data **vdso_data_ptr =\n")

rep("""                {
                    struct clocksource **curr_cs_ptr =
                        (struct clocksource **)find_kernel_symbol_exact(
                            "curr_clocksource");
                    if (curr_cs_ptr && *curr_cs_ptr) {
                        (*curr_cs_ptr)->vdso_clock_mode =
                            VDSO_CLOCKMODE_ARCHTIMER;
                    } else {
                        pr_warn("ksu: set_spoof_cpu failed to resolve 'curr_clocksource'\\n");
                        ++missing;
                    }
                }
""",
    "#if LINUX_VERSION_CODE >= KERNEL_VERSION(5, 0, 0)\n" + """                {
                    struct clocksource **curr_cs_ptr =
                        (struct clocksource **)find_kernel_symbol_exact(
                            "curr_clocksource");
                    if (curr_cs_ptr && *curr_cs_ptr) {
                        (*curr_cs_ptr)->vdso_clock_mode =
                            VDSO_CLOCKMODE_ARCHTIMER;
                    } else {
                        pr_warn("ksu: set_spoof_cpu failed to resolve 'curr_clocksource'\\n");
                        ++missing;
                    }
                }
""" + "#endif\n")

rep("""                {
                    enum vdso_clock_mode *vd_default =
                        (enum vdso_clock_mode *)find_kernel_symbol_exact(
                            "vdso_default");
                    if (vd_default) {
                        *vd_default = VDSO_CLOCKMODE_ARCHTIMER;
                    } else {
                        pr_warn("ksu: set_spoof_cpu failed to resolve 'vdso_default'\\n");
                        ++missing;
                    }
                }
""",
    "#if LINUX_VERSION_CODE >= KERNEL_VERSION(5, 0, 0)\n" + """                {
                    enum vdso_clock_mode *vd_default =
                        (enum vdso_clock_mode *)find_kernel_symbol_exact(
                            "vdso_default");
                    if (vd_default) {
                        *vd_default = VDSO_CLOCKMODE_ARCHTIMER;
                    } else {
                        pr_warn("ksu: set_spoof_cpu failed to resolve 'vdso_default'\\n");
                        ++missing;
                    }
                }
""" + "#endif\n")

print("cpu_spoof replacements:", n)
open(p, "w").write(s)

# app_profile filter_count
p2 = "/home/commandprompt/k414-mod/ksu/policy/app_profile.c"
t = open(p2).read()
old = "    atomic_set(&current->seccomp.filter_count, 0);\n"
new = ("#if LINUX_VERSION_CODE >= KERNEL_VERSION(5, 9, 0)\n"
       "    atomic_set(&current->seccomp.filter_count, 0);\n#endif\n")
if old in t:
    t = t.replace(old, new, 1)
    open(p2, "w").write(t)
    print("app_profile guarded")
else:
    print("app_profile MISS")
