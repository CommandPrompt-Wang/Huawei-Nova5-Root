root = '/home/<user>/k414-mod/ksu'  # 4.14 模块构建树,见 root/kernel/README.md

p = root + '/Kbuild'
s = open(p).read()
needle = 'kernelsu-objs += feature/selinux_hide.o\n'
assert needle in s, 'kbuild anchor'
s = s.replace(needle, needle + 'kernelsu-objs += feature/enforce_hijack.o\n', 1)
open(p, 'w').write(s)

p = root + '/core/init.c'
s = open(p).read()
inc = '#include "feature/selinux_hide.h"\n'
assert inc in s, 'include anchor'
s = s.replace(inc, inc + '#include "feature/enforce_hijack.h"\n', 1)

needle = '''#ifdef MODULE
#ifndef CONFIG_KSU_DEBUG
    /* keep sysfs kobject: allow_shell/ksu_dbg params need to stay accessible */
#endif
#endif
    return 0;
}'''
assert needle in s, 'init anchor'
s = s.replace(needle, '''#ifdef MODULE
#ifndef CONFIG_KSU_DEBUG
    /* keep sysfs kobject: allow_shell/ksu_dbg params need to stay accessible */
#endif
#endif
    ksu_enforce_hijack_init();
    return 0;
}''', 1)

needle2 = '''void __exit kernelsu_exit(void)
{
    // Phase 1: Stop all hooks first to prevent new callbacks
'''
assert needle2 in s, 'exit anchor'
s = s.replace(needle2, needle2 + '    ksu_enforce_hijack_exit();\n', 1)
open(p, 'w').write(s)
print('patched')
