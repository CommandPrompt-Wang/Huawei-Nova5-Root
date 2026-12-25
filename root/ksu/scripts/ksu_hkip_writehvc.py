import os

p = "/home/commandprompt/k414-mod/ksu/hook/arm64/patch_memory.c"
s = open(p).read()

if "hkip_wr" in s:
    print("already patched")
else:
    old = '''    ret = (int)copy_to_kernel_nofault(map, src, len);
    {
        unsigned long rb = 0;
'''
    new = '''    ret = (int)copy_to_kernel_nofault(map, src, len);
    {
        u32 hkip_wr = 0xffffffffU;
        unsigned long rb = 0;
        if (len == 8 && ksu_hkip_resolve()) {
            u64 val = *(u64 *)src;
            hkip_wr = ksu_hkip_hvc3(0xC6001057U, (unsigned long)dst, val);
        }
'''
    print("anchor1", old in s)
    s = s.replace(old, new, 1)

    old2 = '''        ksu_dbg("patchmem verify dst=%px src=%px len=%zu ret=%d map=%px rb=%lx\\n",
                dst, src, len, ret, map, rb);
'''
    new2 = '''        ksu_dbg("patchmem verify dst=%px src=%px len=%zu ret=%d map=%px rb=%lx hvcwrite=%x\\n",
                dst, src, len, ret, map, rb, hkip_wr);
'''
    print("anchor2", old2 in s)
    s = s.replace(old2, new2, 1)
    open(p, "w").write(s)
    print("patched hkip write hvc")
