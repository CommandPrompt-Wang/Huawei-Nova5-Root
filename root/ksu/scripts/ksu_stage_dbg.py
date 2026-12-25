import re

# 1) remove EARLY_RETURN line
p = "/home/commandprompt/k414-mod/ksu/core/init.c"
s = open(p).read()
s = s.replace("    return 0; /* EARLY_RETURN */\n", "")
open(p, "w").write(s)

# 2) add stage markers
markers = [
    ("    ksu_init_symbol_resolver();\n", "S1 resolver"),
    ("    ksu_syscall_hook_init();\n", "S3 syscall_hook_init"),
    ("    ksu_feature_init();\n", "S4 feature_init"),
    ("    ksu_sulog_init();\n", "S5 sulog_init"),
    ("    ksu_adb_root_init();\n", "S6 adb_root_init"),
    ("    ksu_lsm_hook_init();\n", "S7 lsm_hook_init"),
    ("    ksu_selinux_hide_init();\n", "S8 selinux_hide_init"),
    ("    ksu_avc_spoof_init();\n", "S9 avc_spoof_init"),
    ("    ksu_shell_su_adb_only_init();\n", "S10 shell_su_adb_only"),
    ("    ksu_supercalls_init();\n", "S11 supercalls_init"),
    ("    ksu_app_profile_init();\n", "S12 app_profile_init"),
    ("    ksu_extension_init();\n", "S13 extension_init"),
    ("    ksu_extension_register_all();\n", "S14 extension_register_all"),
    ("        apply_kernelsu_rules();\n", "S16 apply_kernelsu_rules"),
    ("        cache_sid();\n", "S17 cache_sid"),
    ("        setup_ksu_cred();\n", "S18 setup_ksu_cred"),
    ("        escape_to_root_for_init();\n", "S19 escape_to_root_for_init"),
    ("        ksu_allowlist_init();\n", "S20 allowlist_init"),
    ("        ksu_load_allow_list();\n", "S21 load_allow_list"),
    ("        ksu_dynamic_manager_load();\n", "S22 dynamic_manager_load"),
    ("        ksu_syscall_hook_manager_init();\n", "S23 syscall_hook_manager_init"),
    ("        ksu_throne_tracker_init();\n", "S24 throne_tracker_init"),
    ("        ksu_observer_init();\n", "S25 observer_init"),
    ("        ksu_file_wrapper_init();\n", "S26 file_wrapper_init"),
    ("        track_throne(false);\n", "S27 track_throne"),
    ("        ksu_avc_spoof_late_init();\n", "S28 avc_spoof_late_init"),
    ("        ksu_feature_apply_forced();\n", "S29 feature_apply_forced"),
    ("        ksu_extension_apply_forced();\n", "S30 extension_apply_forced"),
]
n = 0
for anchor, tag in markers:
    if anchor in s and ('ksu_dbg("%s' % tag) not in s:
        s = s.replace(anchor, anchor + '        ksu_dbg("%s\\n");\n' % tag, 1)
        n += 1
# marker before the late-load branch and after selinux_inode_init block
if 'ksu_dbg("S2' not in s:
    s = s.replace("    if (spoof_release || spoof_version) {\n",
                  '    ksu_dbg("S2 selinux_inode_init\\n");\n    if (spoof_release || spoof_version) {\n', 1)
    n += 1
if 'ksu_dbg("S15' not in s:
    s = s.replace("    if (ksu_late_loaded) {\n", '    ksu_dbg("S15 before late branch\\n");\n    if (ksu_late_loaded) {\n', 1)
    n += 1
if 'ksu_dbg("S16b' not in s:
    s = s.replace('        pr_info("late load mode, skipping kprobe hooks\\n");\n',
                  '        pr_info("late load mode, skipping kprobe hooks\\n");\n        ksu_dbg("S16b late branch entered\\n");\n', 1)
    n += 1
open(p, "w").write(s)
print("markers added:", n)

# 3) ksu_dbg: also append to file
p2 = "/home/commandprompt/k414-mod/ksu/shims414.c"
s2 = open(p2).read()
old = ("    if (len > 0)\n"
       "        strlcat(ksu_dbg_str, buf, sizeof(ksu_dbg_str));\n")
new = ("    if (len > 0) {\n"
       "        struct file *f;\n"
       "        strlcat(ksu_dbg_str, buf, sizeof(ksu_dbg_str));\n"
       "        f = filp_open(\"/data/local/tmp/ksu_dbg.txt\", O_WRONLY | O_CREAT | O_APPEND, 0666);\n"
       "        if (!IS_ERR(f)) {\n"
       "            kernel_write(f, buf, (size_t)len, &f->f_pos);\n"
       "            filp_close(f, NULL);\n"
       "        }\n"
       "    }\n")
if old in s2 and "filp_open(\"/data/local/tmp/ksu_dbg.txt\"" not in s2:
    s2 = s2.replace(old, new, 1)
    open(p2, "w").write(s2)
    print("ksu_dbg file write added")
else:
    print("ksu_dbg patch:", "already" if "ksu_dbg.txt" in s2 else "MISS")
