import re, glob

# 1) compat414.h: declare helper
p = "/home/commandprompt/k414-mod/ksu/compat414.h"
s = open(p).read()
if "ksu_syscall_call" not in s:
    s = s.replace("#endif /* COMPAT414_H */", "#endif /* COMPAT414_H */")  # no-op guard
    s += "\n/* 4.14 arm64: sys_call_table entries take user args (x0..x5), not pt_regs. */\n" \
         "long ksu_syscall_call(int nr, struct pt_regs *regs);\n"
    print("compat decl added")
open(p, "w").write(s)

# 2) shims414.c: implement helper
p2 = "/home/commandprompt/k414-mod/ksu/shims414.c"
t = open(p2).read()
if "ksu_syscall_call" not in t:
    t = t.replace('#include "avc.h"', '#include "avc.h"\n#include <asm/unistd.h>\n#include "hook/syscall_hook.h"', 1)
    t += '''
/* 4.14 arm64 sys_call_table entries receive user arguments in x0..x5, not a
 * pt_regs pointer. __nocfi avoids a type-hash CFI check against sys_* funcs. */
long __nocfi ksu_syscall_call(int nr, struct pt_regs *regs)
{
    typedef long (*ksu_sysfn_t)(unsigned long, unsigned long, unsigned long,
                                unsigned long, unsigned long, unsigned long);
    ksu_sysfn_t fn;

    if (!ksu_syscall_table || nr < 0 || nr >= __NR_syscalls)
        return -ENOSYS;
    fn = (ksu_sysfn_t)READ_ONCE(ksu_syscall_table[nr]);
    return fn(regs->regs[0], regs->regs[1], regs->regs[2],
              regs->regs[3], regs->regs[4], regs->regs[5]);
}
'''
    print("shim helper added")
open(p2, "w").write(t)

# 3) replace call sites in arm64-relevant files
files = ["feature/sucompat.c", "hook/syscall_event_bridge.c",
         "supercall/supercall.c", "preinit/preinit.c"]
total = 0
for f in files:
    fp = "/home/commandprompt/k414-mod/ksu/" + f
    try:
        u = open(fp).read()
    except FileNotFoundError:
        print("missing", f); continue
    new, n = re.subn(r'ksu_syscall_table\[([^\]]+)\]\(regs\)', r'ksu_syscall_call(\1, regs)', u)
    if n:
        open(fp, "w").write(new)
        total += n
        print(f, n)
print("total replaced", total)

# 4) rewrite dispatcher for 4.14 ABI
p3 = "/home/commandprompt/k414-mod/ksu/hook/arm64/syscall_hook.c"
d = open(p3).read()
old = '''static long __nocfi ksu_syscall_dispatcher(const struct pt_regs *regs)
{
    if (regs->syscallno != ksu_dispatcher_nr)
        return -ENOSYS;

    int orig_nr = (int)PT_REGS_ORIG_SYSCALL(regs);

    if (regs->syscallno == orig_nr)
        return -ENOSYS;

    // Restore registers to original state before dispatching
    ((struct pt_regs *)regs)->syscallno = orig_nr;
    PT_REGS_ORIG_SYSCALL((struct pt_regs *)regs) = orig_nr;

    if (likely(orig_nr >= 0 && orig_nr < __NR_syscalls)) {
        ksu_syscall_hook_fn fn = READ_ONCE(syscall_hooks[orig_nr]);
        if (likely(fn))
            return fn(orig_nr, regs);
    }

    return -ENOSYS;
}
'''
new = '''/* 4.14 arm64 ABI: sys_call_table entries are called with the user arguments
 * (x0..x5), not a pt_regs pointer. The original syscall number was stashed in
 * regs[8] (and regs->syscallno set to the dispatcher slot) by the sys_enter
 * tracepoint handler, so recover pt_regs from the task's kernel stack. */
static long __nocfi ksu_syscall_dispatcher(const struct pt_regs *regs_unused)
{
    struct pt_regs *regs = task_pt_regs(current);
    int orig_nr;

    if (regs->syscallno != ksu_dispatcher_nr)
        return -ENOSYS;

    orig_nr = (int)PT_REGS_ORIG_SYSCALL(regs);

    if (regs->syscallno == orig_nr)
        return -ENOSYS;

    regs->syscallno = orig_nr;
    PT_REGS_ORIG_SYSCALL(regs) = orig_nr;

    if (likely(orig_nr >= 0 && orig_nr < __NR_syscalls)) {
        ksu_syscall_hook_fn fn = READ_ONCE(syscall_hooks[orig_nr]);
        if (likely(fn))
            return fn(orig_nr, regs);
    }

    return -ENOSYS;
}
'''
if old in d:
    d = d.replace(old, new, 1)
    print("dispatcher rewritten")
else:
    print("dispatcher MISS")
open(p3, "w").write(d)
