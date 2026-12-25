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

def pm(s):
    if "ksu_patch_selftest" in s:
        return s
    add = '''
u64 ksu_patch_test_word = 0x1122334455667788ULL;

void ksu_patch_selftest(void)
{
    int perr = 0;
    u64 src = 0xaabbccddeeff0011ULL;
    u64 old, rb = 0;
    unsigned long pa = phys_from_virt((unsigned long)&ksu_patch_test_word, &perr);
    void *map = set_fixmap_offset(FIX_TEXT_POKE0, pa);

    old = *(volatile u64 *)map;
    copy_to_kernel_nofault(map, &src, 8);
    rb = *(volatile u64 *)map;
    clear_fixmap(FIX_TEXT_POKE0);
    ksu_dbg("fixmap selftest pa=%lx perr=%d old=%llx rb=%llx var=%llx\\n",
            pa, perr, old, rb, ksu_patch_test_word);
}
'''
    anchor = '#endif /* __aarch64__ */'
    if anchor in s:
        s = s.replace(anchor, add + anchor, 1)
    return s

def hdr(s):
    if "ksu_patch_selftest" not in s:
        s = s.replace("int ksu_patch_text(void *dst, void *src, size_t len, int flags);",
                      "int ksu_patch_text(void *dst, void *src, size_t len, int flags);\nvoid ksu_patch_selftest(void);")
    return s

def hook(s):
    anchor = '    ksu_syscall_table = (syscall_fn_t *)ksu_resolve_symbol_for_functable_hook("sys_call_table");\n'
    add = '    ksu_patch_selftest();\n'
    if add not in s and anchor in s:
        s = s.replace(anchor, anchor + add, 1)
    return s

patch("hook/arm64/patch_memory.c", pm)
patch("hook/patch_memory.h", hdr)
patch("hook/arm64/syscall_hook.c", hook)
print("done patchtest")
