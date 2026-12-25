import re

# 1) asm-based __flush_dcache_area (avoid CFI-checked indirect call)
p = "/home/commandprompt/k414-mod/ksu/shims414.c"
s = open(p).read()
old = '''static void (*p_flush_dcache_area)(void *, size_t);

void __flush_dcache_area(void *addr, size_t len)
{
    RESOLVE_FN(p_flush_dcache_area, "__flush_dcache_area");
    if (p_flush_dcache_area)
        p_flush_dcache_area(addr, len);
}
'''
new = '''/* Inline dc civac: calling the kernel's __flush_dcache_area indirectly trips
 * CFI because the module's type hash does not match the vendor kernel's. */
void __flush_dcache_area(void *addr, size_t len)
{
    unsigned long start = (unsigned long)addr;
    unsigned long end = start + len;
    unsigned long line;

    asm volatile("mrs %0, ctr_el0" : "=r"(line));
    line = 4UL << ((line >> 16) & 0xfUL);
    if (!line)
        line = 64;
    start &= ~(line - 1);
    for (; start < end; start += line)
        asm volatile("dc civac, %0" :: "r"(start) : "memory");
    asm volatile("dsb sy" ::: "memory");
    asm volatile("isb" ::: "memory");
}
'''
if old in s:
    s = s.replace(old, new, 1)
    print("flush shim replaced")
else:
    print("flush shim MISS")
open(p, "w").write(s)

# 2) sys_ni_syscall fallback name for 4.14
p2 = "/home/commandprompt/k414-mod/ksu/hook/arm64/syscall_hook.c"
t = open(p2).read()
old2 = '    ni_syscall = (unsigned long)ksu_resolve_symbol_for_functable_hook("__arm64_sys_ni_syscall");\n'
new2 = ('    ni_syscall = (unsigned long)ksu_resolve_symbol_for_functable_hook("__arm64_sys_ni_syscall");\n'
        '    if (!ni_syscall)\n'
        '        ni_syscall = (unsigned long)ksu_resolve_symbol_for_functable_hook("sys_ni_syscall");\n')
if old2 in t:
    t = t.replace(old2, new2, 1)
    print("ni_syscall fallback added")
else:
    print("ni_syscall MISS")
open(p2, "w").write(t)
