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

# patch_memory.c: capture readback from the fixmap after the write
def pm(s):
    if "patchmem verify" in s:
        return s
    old = '''    ret = (int)copy_to_kernel_nofault(map, src, len);

    clear_fixmap(FIX_TEXT_POKE0);
'''
    new = '''    ret = (int)copy_to_kernel_nofault(map, src, len);
    {
        unsigned long rb = 0;
        memcpy(&rb, map, len < sizeof(rb) ? len : sizeof(rb));
        ksu_dbg("patchmem verify dst=%px src=%px len=%zu ret=%d map=%px rb=%lx\\n",
                dst, src, len, ret, map, rb);
    }

    clear_fixmap(FIX_TEXT_POKE0);
'''
    if old in s:
        s = s.replace(old, new, 1)
    return s

# syscall_hook.c: log phys and post-patch value
def hook(s):
    old = '''    if (ksu_patch_text(&ksu_syscall_table[nr], &fn, sizeof(fn), KSU_PATCH_TEXT_FLUSH_DCACHE)) {
        ksu_dbg("patch nr=%d FAILED\\n", nr);
        pr_err("patch syscall %d failed\\n", nr);
        return -EIO;
    }

    return 0;'''
    new = '''    {
        int perr = 0;
        unsigned long pa = phys_from_virt((unsigned long)&ksu_syscall_table[nr], &perr);
        int pr = ksu_patch_text(&ksu_syscall_table[nr], &fn, sizeof(fn), KSU_PATCH_TEXT_FLUSH_DCACHE);
        ksu_dbg("patch nr=%d pa=%lx perr=%d ret=%d readback=%px want=%px\\n",
                nr, pa, perr, pr, (void *)READ_ONCE(ksu_syscall_table[nr]), (void *)fn);
        if (pr) {
            ksu_dbg("patch nr=%d FAILED\\n", nr);
            pr_err("patch syscall %d failed\\n", nr);
            return -EIO;
        }
    }

    return 0;'''
    if old in s:
        s = s.replace(old, new, 1)
    return s

patch("hook/arm64/patch_memory.c", pm)
patch("hook/arm64/syscall_hook.c", hook)
print("done patchdbg")
