import os

p = "/home/commandprompt/k414-mod/ksu/hook/arm64/patch_memory.c"
s = open(p).read()

if "ksu_hkip_hvc3" in s:
    print("already patched")
else:
    # include kallsyms
    if "#include <linux/kallsyms.h>" not in s:
        s = s.replace('#include "linux/cpumask.h"',
                      '#include <linux/kallsyms.h>\n#include "linux/cpumask.h"', 1)

    helpers = '''
/* ---- HKIP rodata protection bypass ----
 * mark_constdata_ro() registers .rodata with the hypervisor via HVC
 * (HKIP_HVC_RO_REGISTER); stores to those pages are silently dropped.  Try the
 * HHEE unregister/register HVC pair around the patch. */
static u32 (*ksu_hkip_hvc3)(u32, unsigned long, unsigned long);

static bool ksu_hkip_resolve(void)
{
    if (!ksu_hkip_hvc3)
        ksu_hkip_hvc3 = (void *)kallsyms_lookup_name("hkip_hvc3");
    return ksu_hkip_hvc3 != NULL;
}

static u32 ksu_hkip_ro_mod_unregister(void *addr, unsigned long size)
{
    if (!ksu_hkip_resolve())
        return 0xffffffffU;
    return ksu_hkip_hvc3(0xC6001033U, (unsigned long)addr & PAGE_MASK, size);
}

static u32 ksu_hkip_ro_register(void *addr, unsigned long size)
{
    if (!ksu_hkip_hvc3)
        return 0xffffffffU;
    return ksu_hkip_hvc3(0xC6001030U, (unsigned long)addr & PAGE_MASK, size);
}
'''
    anchor = "static int ksu_patch_text_nosync(void *dst, void *src, size_t len, int flags)\n{\n"
    if anchor in s:
        s = s.replace(anchor, helpers + "\n" + anchor, 1)

    old = '''    void *map = set_fixmap_offset(FIX_TEXT_POKE0, phy);

    ret = (int)copy_to_kernel_nofault(map, src, len);
'''
    new = '''    u32 hkip_ur = ksu_hkip_ro_mod_unregister((void *)p, PAGE_SIZE);
    u32 hkip_rr = 0xffffffffU;
    void *map = set_fixmap_offset(FIX_TEXT_POKE0, phy);

    ret = (int)copy_to_kernel_nofault(map, src, len);
'''
    if old in s:
        s = s.replace(old, new, 1)

    old2 = '''    clear_fixmap(FIX_TEXT_POKE0);

    if (!ret) {
'''
    new2 = '''    clear_fixmap(FIX_TEXT_POKE0);
    if (hkip_ur == 0)
        hkip_rr = ksu_hkip_ro_register((void *)p, PAGE_SIZE);
    ksu_dbg("hkip patch dst=%px unreg=%x rereg=%x\\n", dst, hkip_ur, hkip_rr);

    if (!ret) {
'''
    if old2 in s:
        s = s.replace(old2, new2, 1)

    open(p, "w").write(s)
    print("patched hkip unprotect")
