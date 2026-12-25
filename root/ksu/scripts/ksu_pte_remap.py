import os

p = "/home/commandprompt/k414-mod/ksu/hook/arm64/patch_memory.c"
s = open(p).read()

if "ksu_try_remap_patch" in s:
    print("already patched")
else:
    # includes
    if "#include <asm/tlbflush.h>" not in s:
        s = s.replace('#include "asm/cacheflush.h"',
                      '#include "asm/cacheflush.h"\n#include <asm/tlbflush.h>\n#include <asm/pgtable.h>', 1)

    helper = '''
/* ---- fallback when the hypervisor drops writes to protected rodata:
 * remap the page to a module-owned writable page that carries the patched
 * contents.  The sys_call_table VA stays the same; only its PTE PFN changes. */
#define KSU_REMAP_PAGES 4
static u8 ksu_remap_pool[KSU_REMAP_PAGES][PAGE_SIZE] __aligned(PAGE_SIZE);
static unsigned long ksu_remap_va[KSU_REMAP_PAGES];
static int ksu_remap_count;

static pte_t *ksu_pte_from_virt(unsigned long addr, int *err)
{
    struct mm_struct *mm = ksu_get_init_mm();
    pgd_t *pgd;
    p4d_t *p4d;
    pud_t *pud;
    pmd_t *pmd;
    pte_t *pte;

    *err = 0;
    pgd = pgd_offset(mm, addr);
    if (pgd_none(*pgd) || pgd_bad(*pgd))
        goto fail;
    p4d = p4d_offset(pgd, addr);
    if (p4d_none(*p4d) || p4d_bad(*p4d))
        goto fail;
    pud = pud_offset(p4d, addr);
    if (pud_none(*pud) || pud_bad(*pud) || pud_sect(*pud))
        goto fail;
    pmd = pmd_offset(pud, addr);
    if (pmd_none(*pmd) || pmd_bad(*pmd) || pmd_sect(*pmd))
        goto fail;
    pte = pte_offset_kernel(pmd, addr);
    if (!pte || !pte_present(*pte))
        goto fail;
    return pte;
fail:
    *err = -ENOENT;
    return NULL;
}

static void *ksu_get_remap_page(unsigned long page_va, bool *fresh)
{
    int i;

    for (i = 0; i < ksu_remap_count; i++) {
        if (ksu_remap_va[i] == page_va) {
            *fresh = false;
            return ksu_remap_pool[i];
        }
    }
    if (ksu_remap_count >= KSU_REMAP_PAGES)
        return NULL;
    ksu_remap_va[ksu_remap_count] = page_va;
    *fresh = true;
    return ksu_remap_pool[ksu_remap_count++];
}

static bool ksu_try_remap_patch(void *dst, void *src, size_t len)
{
    unsigned long page_va = (unsigned long)dst & PAGE_MASK;
    unsigned long off = (unsigned long)dst & ~PAGE_MASK;
    void *new_page;
    bool fresh = false;
    int perr = 0, pterr = 0;
    unsigned long new_pa;
    pte_t *pte;
    pteval_t val, newval;

    if (off + len > PAGE_SIZE)
        return false;
    new_page = ksu_get_remap_page(page_va, &fresh);
    if (!new_page)
        return false;
    if (fresh)
        memcpy(new_page, (void *)page_va, PAGE_SIZE);
    memcpy((u8 *)new_page + off, src, len);
    if (!fresh)
        return true;

    pte = ksu_pte_from_virt(page_va, &pterr);
    if (!pte)
        return false;
    new_pa = phys_from_virt((unsigned long)new_page, &perr);
    if (perr)
        return false;
    val = pte_val(*pte);
    newval = (val & ~(PHYS_MASK & PAGE_MASK)) | (new_pa & PHYS_MASK & PAGE_MASK);
    set_pte(pte, __pte(newval));
    dsb(ishst);
    flush_tlb_kernel_range(page_va, page_va + PAGE_SIZE);
    ksu_dbg("remap done va=%lx oldpte=%llx newpte=%llx newpa=%lx\\n",
            page_va, (unsigned long long)val, (unsigned long long)newval, new_pa);
    return true;
}
'''
    anchor = "static int __nocfi ksu_patch_text_nosync(void *dst, void *src, size_t len, int flags)\n"
    if anchor in s:
        s = s.replace(anchor, helper + "\n" + anchor, 1)

    # capture whether the fixmap write actually landed
    old = '''    {
        u32 hkip_wr = 0xffffffffU;
        unsigned long rb = 0;
'''
    new = '''    {
        u32 hkip_wr = 0xffffffffU;
        unsigned long rb = 0;
        bool landed;
'''
    if old in s:
        s = s.replace(old, new, 1)

    old2 = '''        ksu_dbg("patchmem verify dst=%px src=%px len=%zu ret=%d map=%px rb=%lx hvcwrite=%x\\n",
                dst, src, len, ret, map, rb, hkip_wr);
    }
'''
    new2 = '''        ksu_dbg("patchmem verify dst=%px src=%px len=%zu ret=%d map=%px rb=%lx hvcwrite=%x\\n",
                dst, src, len, ret, map, rb, hkip_wr);
        landed = (ret == 0) && (memcmp(map, src, len) == 0);
        if (!landed) {
            bool ok = ksu_try_remap_patch(dst, src, len);
            ksu_dbg("remap patch dst=%px landed=%d ok=%d\\n", dst, (int)landed, (int)ok);
            if (ok)
                ret = 0;
            else if (ret == 0)
                ret = -EIO;
        }
    }
'''
    if old2 in s:
        s = s.replace(old2, new2, 1)

    open(p, "w").write(s)
    print("patched pte remap fallback")
