p = "/home/commandprompt/k414-mod/ksu/include/util.h"
s = open(p).read()
old = "#if LINUX_VERSION_CODE >= KERNEL_VERSION(6, 6, 0)\n#define ksu_avc_has_perm_compat(...) avc_has_perm(__VA_ARGS__)"
new = "#if LINUX_VERSION_CODE >= KERNEL_VERSION(6, 6, 0) || LINUX_VERSION_CODE < KERNEL_VERSION(5, 0, 0)\n#define ksu_avc_has_perm_compat(...) avc_has_perm(__VA_ARGS__)"
if old in s:
    s = s.replace(old, new, 1)
    open(p, "w").write(s)
    print("util.h patched")
else:
    print("util.h not matched")
