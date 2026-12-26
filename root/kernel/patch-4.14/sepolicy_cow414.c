// SPDX-License-Identifier: GPL-2.0
/*
 * 4.14 Huawei (HKIP/prmem) SELinux policy editing for route 1.
 *
 * The policy data lives in prmem pages that are write-protected at runtime.
 * We therefore never write to existing policy memory: every structure we
 * need to change is deep-copied into kmalloc memory and the pointer in the
 * (writable) policydb is swapped.  prmem has no free pages at runtime, so
 * the kernel's own prmem based add_type/add_rule would fail anyway.
 */
#include <linux/kernel.h>
#include <linux/slab.h>
#include <linux/string.h>
#include <linux/errno.h>
#include "selinux/sepolicy.h"
#include "ss/ebitmap.h"
#include "ss/hashtab.h"
#include "ss/avtab.h"
#include "ss/constraint.h"
#include "klog.h" // IWYU pragma: keep

void ksu_log(const char *fmt, ...);

#define KM_GFP GFP_ATOMIC

/* ---------------- ebitmap helpers (copy-on-write, kmalloc) ---------------- */

static struct ebitmap_node *km_ebitmap_copy_chain(struct ebitmap_node *old)
{
    struct ebitmap_node *head = NULL, **tail = &head;

    while (old) {
        struct ebitmap_node *c = kmemdup(old, sizeof(*c), KM_GFP);
        if (!c) {
            while (head) {
                struct ebitmap_node *n = head;
                head = head->next;
                kfree(n);
            }
            return NULL;
        }
        c->next = NULL;
        *tail = c;
        tail = &c->next;
        old = old->next;
    }
    return head;
}

static int km_ebitmap_set_bit(struct ebitmap *e, unsigned long bit)
{
    struct ebitmap_node *head, *n, *prev = NULL, *nn;
    unsigned long start = bit - (bit % EBITMAP_SIZE);

    if (e->node) {
        head = km_ebitmap_copy_chain(e->node);
        if (!head)
            return -ENOMEM;
    } else {
        head = NULL;
    }
    n = head;
    while (n && n->startbit < start) {
        prev = n;
        n = n->next;
    }
    if (n && n->startbit == start) {
        n->maps[(bit - start) / EBITMAP_UNIT_SIZE] |=
            1UL << ((bit - start) % EBITMAP_UNIT_SIZE);
    } else {
        nn = kzalloc(sizeof(*nn), KM_GFP);
        if (!nn)
            return -ENOMEM;
        nn->startbit = (u32)start;
        nn->maps[(bit - start) / EBITMAP_UNIT_SIZE] |=
            1UL << ((bit - start) % EBITMAP_UNIT_SIZE);
        nn->next = n;
        if (prev)
            prev->next = nn;
        else
            head = nn;
    }
    e->node = head;
    if (e->highbit < start + EBITMAP_SIZE)
        e->highbit = start + EBITMAP_SIZE;
    return 0;
}

static int km_ebitmap_get_bit(struct ebitmap *e, unsigned long bit)
{
    struct ebitmap_node *n;

    if (e->highbit < bit)
        return 0;
    n = e->node;
    while (n && n->startbit <= bit) {
        if ((unsigned long)n->startbit + EBITMAP_SIZE > bit) {
            unsigned long ofs = bit - n->startbit;
            return !!(n->maps[ofs / EBITMAP_UNIT_SIZE] &
                      (1UL << (ofs % EBITMAP_UNIT_SIZE)));
        }
        n = n->next;
    }
    return 0;
}

/* Replace the whole permissive map with bits 0..maxbit set (all types). */
static bool km_ebitmap_set_all(struct ebitmap *e, unsigned long maxbit)
{
    struct ebitmap_node *head = NULL, **tail = &head;
    unsigned long start;

    for (start = 0; start <= maxbit; start += EBITMAP_SIZE) {
        struct ebitmap_node *n = kzalloc(sizeof(*n), KM_GFP);

        if (!n) {
            while (head) {
                struct ebitmap_node *tmp = head;
                head = head->next;
                kfree(tmp);
            }
            return false;
        }
        n->startbit = (u32)start;
        memset(n->maps, 0xff, sizeof(n->maps));
        *tail = n;
        tail = &n->next;
    }
    e->node = head;
    e->highbit = maxbit + 1;
    return true;
}

/* ---------------- symtab helpers ---------------- */

static void *km_symtab_search(struct symtab *s, const char *name)
{
    struct hashtab *h = s->table;
    u32 i;

    if (!h || !h->htable)
        return NULL;
    for (i = 0; i < h->size; i++) {
        struct hashtab_node *n;
        for (n = h->htable[i]; n; n = n->next) {
            if (n->key && !strcmp((const char *)n->key, name))
                return n->datum;
        }
    }
    return NULL;
}

static u32 km_symhash(const char *name, u32 size)
{
    u32 val = 0, len = (u32)strlen(name), i;

    for (i = 0; i < len; i++)
        val = (val << 4 | (val >> 28)) ^ (u8)name[i];
    return val & (size - 1);
}

/* Copy a symtab hashtab, adding one new node (used for p_types). */
static struct hashtab *km_dup_hashtab_insert(struct hashtab *old, char *name, void *datum)
{
    struct hashtab *nh;
    struct hashtab_node **ht, *head = NULL, **tail = &head, *cur, *prev = NULL, *nn;
    u32 hvalue;

    nh = kmemdup(old, sizeof(*nh), KM_GFP);
    ht = kmalloc_array(old->size, sizeof(*ht), KM_GFP);
    if (!nh || !ht) {
        kfree(nh);
        kfree(ht);
        return NULL;
    }
    memcpy(ht, old->htable, sizeof(*ht) * old->size);
    hvalue = km_symhash(name, old->size);
    for (cur = old->htable[hvalue]; cur; cur = cur->next) {
        struct hashtab_node *c = kmemdup(cur, sizeof(*c), KM_GFP);
        if (!c) {
            kfree(nh);
            kfree(ht);
            return NULL;
        }
        c->next = NULL;
        *tail = c;
        tail = &c->next;
    }
    for (cur = head; cur; prev = cur, cur = cur->next) {
        int cmp = strcmp(name, (const char *)cur->key);
        if (cmp < 0)
            break;
        if (cmp == 0)
            return NULL;
    }
    nn = kzalloc(sizeof(*nn), KM_GFP);
    if (!nn) {
        kfree(nh);
        kfree(ht);
        return NULL;
    }
    nn->key = name;
    nn->datum = datum;
    nn->next = cur;
    if (prev)
        prev->next = nn;
    else
        head = nn;
    ht[hvalue] = head;
    nh->htable = ht;
    nh->nel = old->nel + 1;
    return nh;
}

/* Deep-copy all p_roles nodes, replacing datum with the copied role_datum. */
static struct hashtab *km_dup_roles_hashtab(struct hashtab *old, struct role_datum **by_val)
{
    struct hashtab *nh;
    struct hashtab_node **ht;
    u32 i;

    nh = kmemdup(old, sizeof(*nh), KM_GFP);
    ht = kmalloc_array(old->size, sizeof(*ht), KM_GFP);
    if (!nh || !ht) {
        kfree(nh);
        kfree(ht);
        return NULL;
    }
    memcpy(ht, old->htable, sizeof(*ht) * old->size);
    for (i = 0; i < old->size; i++) {
        struct hashtab_node *cur, *head = NULL, **tail = &head;

        for (cur = old->htable[i]; cur; cur = cur->next) {
            struct role_datum *rd = (struct role_datum *)cur->datum;
            struct hashtab_node *c = kmemdup(cur, sizeof(*c), KM_GFP);
            if (!c) {
                kfree(nh);
                kfree(ht);
                return NULL;
            }
            c->datum = by_val[rd->value - 1];
            c->next = NULL;
            *tail = c;
            tail = &c->next;
        }
        ht[i] = head;
    }
    nh->htable = ht;
    return nh;
}

/* ---------------- avtab helpers (copy-on-write buckets, kmalloc) ---------------- */

static inline int km_avtab_hash(struct avtab_key *keyp, u32 mask)
{
    static const u32 c1 = 0xcc9e2d51, c2 = 0x1b873593;
    static const u32 r1 = 15, r2 = 13, m = 5, n = 0xe6546b64;
    u32 hash = 0;
#define KM_MIX(input)                                        \
    {                                                        \
        u32 v = (input);                                     \
        v *= c1;                                             \
        v = (v << r1) | (v >> (32 - r1));                    \
        v *= c2;                                             \
        hash ^= v;                                           \
        hash = (hash << r2) | (hash >> (32 - r2));           \
        hash = hash * m + n;                                 \
    }
    KM_MIX(keyp->target_class);
    KM_MIX(keyp->target_type);
    KM_MIX(keyp->source_type);
#undef KM_MIX

    hash ^= hash >> 16;
    hash *= 0x85ebca6b;
    hash ^= hash >> 13;
    hash *= 0xc2b2ae35;
    hash ^= hash >> 16;

    return hash & mask;
}

static bool km_avtab_prepare(struct policydb *db)
{
    struct avtab *h = &db->te_avtab;
    struct avtab_node **ht;

    if (!h->htable || !h->nslot)
        return false;
    ht = kmalloc_array(h->nslot, sizeof(*ht), KM_GFP);
    if (!ht)
        return false;
    memcpy(ht, h->htable, sizeof(*ht) * h->nslot);
    h->htable = ht;
    return true;
}

static struct avtab_node *km_avtab_search_node(struct avtab *h, struct avtab_key *key)
{
    int hvalue;
    struct avtab_node *cur;
    u16 specified = key->specified & ~(AVTAB_ENABLED | AVTAB_ENABLED_OLD);

    if (!h || !h->htable)
        return NULL;
    hvalue = km_avtab_hash(key, h->mask);
    for (cur = h->htable[hvalue]; cur; cur = cur->next) {
        if (key->source_type == cur->key.source_type &&
            key->target_type == cur->key.target_type &&
            key->target_class == cur->key.target_class &&
            (specified & cur->key.specified))
            return cur;
        if (key->source_type < cur->key.source_type)
            break;
        if (key->source_type == cur->key.source_type &&
            key->target_type < cur->key.target_type)
            break;
        if (key->source_type == cur->key.source_type &&
            key->target_type == cur->key.target_type &&
            key->target_class < cur->key.target_class)
            break;
    }
    return NULL;
}

static struct avtab_node *km_avtab_insert_nonunique(struct avtab *h, struct avtab_key *key,
                                                    struct avtab_datum *datum)
{
    int hvalue;
    struct avtab_node *cur, *head = NULL, **tail = &head, *prev = NULL, *nn;
    u16 specified = key->specified & ~(AVTAB_ENABLED | AVTAB_ENABLED_OLD);

    if (!h || !h->htable)
        return NULL;
    hvalue = km_avtab_hash(key, h->mask);
    for (cur = h->htable[hvalue]; cur; cur = cur->next) {
        struct avtab_node *c = kmemdup(cur, sizeof(*c), KM_GFP);
        if (!c)
            return NULL;
        c->next = NULL;
        *tail = c;
        tail = &c->next;
    }
    for (cur = head; cur; prev = cur, cur = cur->next) {
        if (key->source_type == cur->key.source_type &&
            key->target_type == cur->key.target_type &&
            key->target_class == cur->key.target_class &&
            (specified & cur->key.specified))
            break;
        if (key->source_type < cur->key.source_type)
            break;
        if (key->source_type == cur->key.source_type &&
            key->target_type < cur->key.target_type)
            break;
        if (key->source_type == cur->key.source_type &&
            key->target_type == cur->key.target_type &&
            key->target_class < cur->key.target_class)
            break;
    }
    nn = kzalloc(sizeof(*nn), KM_GFP);
    if (!nn)
        return NULL;
    nn->key = *key;
    nn->datum = *datum;
    nn->next = cur;
    if (prev)
        prev->next = nn;
    else
        head = nn;
    h->htable[hvalue] = head;
    h->nel++;
    return nn;
}

static struct avtab_node *km_get_avtab_node(struct policydb *db, struct avtab_key *key)
{
    static bool avtab_ready;
    struct avtab_node *node, *nn;
    struct avtab_datum avdatum;

    if (!avtab_ready) {
        if (!km_avtab_prepare(db))
            return NULL;
        avtab_ready = true;
    }
    node = km_avtab_search_node(&db->te_avtab, key);
    if (node) {
        /* The found node may live in read-only prmem; copy its datum into a
         * new kmalloc node instead of modifying it in place.  Duplicate
         * allowed/auditallow nodes are ORed, auditdeny nodes are ANDed. */
        avdatum = node->datum;
    } else {
        avdatum.u.data = key->specified == AVTAB_AUDITDENY ? ~0U : 0U;
    }
    nn = km_avtab_insert_nonunique(&db->te_avtab, key, &avdatum);
    if (nn)
        db->len += sizeof(*key) + sizeof(avdatum);
    return nn;
}

/* ---------------- role / type / attribute operations ---------------- */

static bool km_roles_add_type(struct policydb *db, u32 type_value)
{
    u32 n = db->p_roles.nprim, i;
    struct role_datum **arr, **by_val;
    struct hashtab *nh;

    arr = kcalloc(n, sizeof(*arr), KM_GFP);
    by_val = kcalloc(n, sizeof(*by_val), KM_GFP);
    if (!arr || !by_val) {
        kfree(arr);
        kfree(by_val);
        return false;
    }
    for (i = 0; i < n; i++) {
        struct role_datum *old = db->role_val_to_struct[i], *nr;

        if (!old)
            continue;
        nr = kmemdup(old, sizeof(*nr), KM_GFP);
        if (!nr)
            return false;
        nr->types.node = km_ebitmap_copy_chain(old->types.node);
        if (old->types.node && !nr->types.node) {
            kfree(nr);
            return false;
        }
        nr->types.highbit = old->types.highbit;
        km_ebitmap_set_bit(&nr->types, type_value - 1);
        arr[i] = nr;
        by_val[old->value - 1] = nr;
    }
    nh = km_dup_roles_hashtab(db->p_roles.table, by_val);
    if (!nh)
        return false;
    db->p_roles.table = nh;
    db->role_val_to_struct = arr;
    kfree(by_val);
    return true;
}

static bool add_type(struct policydb *db, const char *type_name, bool attr)
{
    struct type_datum *type, *nt;
    char *key;
    u32 value, old_nprim;
    size_t new_size;
    struct ebitmap *new_map;
    struct type_datum **new_val;
    char **new_names;
    struct hashtab *new_ptypes;
    int i;

    type = km_symtab_search(&db->p_types, type_name);
    if (type)
        return true;

    old_nprim = db->p_types.nprim;
    value = old_nprim + 1;

    nt = kzalloc(sizeof(*nt), KM_GFP);
    key = kstrdup(type_name, KM_GFP);
    if (!nt || !key) {
        kfree(nt);
        kfree(key);
        return false;
    }
    nt->primary = 1;
    nt->value = value;
    nt->attribute = attr ? 1 : 0;

    new_size = sizeof(struct ebitmap) * value;
    new_map = kmalloc(new_size, KM_GFP);
    new_val = kmalloc(sizeof(*new_val) * value, KM_GFP);
    new_names = kmalloc(sizeof(char *) * value, KM_GFP);
    if (!new_map || !new_val || !new_names) {
        kfree(nt);
        kfree(key);
        kfree(new_map);
        kfree(new_val);
        kfree(new_names);
        return false;
    }
    if (db->type_attr_map && old_nprim)
        memcpy(new_map, db->type_attr_map, sizeof(struct ebitmap) * old_nprim);
    ebitmap_init(&new_map[value - 1], HISI_SELINUX_EBITMAP_RO);
    km_ebitmap_set_bit(&new_map[value - 1], value - 1);

    if (db->type_val_to_struct && old_nprim)
        memcpy(new_val, db->type_val_to_struct, sizeof(*new_val) * old_nprim);
    new_val[value - 1] = nt;

    if (db->sym_val_to_name[SYM_TYPES] && old_nprim)
        memcpy(new_names, db->sym_val_to_name[SYM_TYPES], sizeof(char *) * old_nprim);
    new_names[value - 1] = key;

    new_ptypes = km_dup_hashtab_insert(db->p_types.table, key, nt);
    if (!new_ptypes)
        return false;

    if (!km_roles_add_type(db, value))
        return false;

    db->p_types.table = new_ptypes;
    db->type_attr_map = new_map;
    db->type_val_to_struct = new_val;
    db->sym_val_to_name[SYM_TYPES] = new_names;
    db->p_types.nprim = value;
    ksu_log("R1 add_type %s value=%u attr=%d\n", type_name, value, attr);
    return true;
}

static void add_typeattribute_raw(struct policydb *db, struct type_datum *type,
                                  struct type_datum *attr)
{
    struct ebitmap *sattr = &db->type_attr_map[type->value - 1];

    km_ebitmap_set_bit(sattr, attr->value - 1);
}

static bool add_typeattribute(struct policydb *db, const char *type, const char *attr)
{
    struct type_datum *type_d = km_symtab_search(&db->p_types, type);
    struct type_datum *attr_d;

    if (!type_d) {
        ksu_log("R1 add_typeattribute: type %s missing\n", type);
        return false;
    }
    if (type_d->attribute) {
        ksu_log("R1 add_typeattribute: %s is attribute\n", type);
        return false;
    }
    attr_d = km_symtab_search(&db->p_types, attr);
    if (!attr_d || !attr_d->attribute) {
        ksu_log("R1 add_typeattribute: attr %s missing\n", attr);
        return false;
    }
    add_typeattribute_raw(db, type_d, attr_d);
    return true;
}

static bool set_type_state(struct policydb *db, const char *type_name, bool permissive)
{
    struct type_datum *type = km_symtab_search(&db->p_types, type_name);

    if (!type) {
        ksu_log("R1 set_type_state: type %s missing\n", type_name);
        return false;
    }
    if (permissive)
        return km_ebitmap_set_bit(&db->permissive_map, type->value) == 0;
    return true;
}

/* ---------------- av rules ---------------- */

static void add_rule_raw(struct policydb *db, struct type_datum *src,
                         struct type_datum *tgt, struct class_datum *cls,
                         struct perm_datum *perm, int effect, bool invert)
{
    if (src == NULL) {
        struct hashtab *h = db->p_types.table;
        u32 i;
        for (i = 0; i < h->size; i++) {
            struct hashtab_node *node;
            for (node = h->htable[i]; node; node = node->next) {
                struct type_datum *type = (struct type_datum *)node->datum;
                if (type->attribute)
                    add_rule_raw(db, type, tgt, cls, perm, effect, invert);
            }
        }
    } else if (tgt == NULL) {
        struct hashtab *h = db->p_types.table;
        u32 i;
        for (i = 0; i < h->size; i++) {
            struct hashtab_node *node;
            for (node = h->htable[i]; node; node = node->next) {
                struct type_datum *type = (struct type_datum *)node->datum;
                if (type->attribute)
                    add_rule_raw(db, src, type, cls, perm, effect, invert);
            }
        }
    } else if (cls == NULL) {
        struct hashtab *h = db->p_classes.table;
        u32 i;
        for (i = 0; i < h->size; i++) {
            struct hashtab_node *node;
            for (node = h->htable[i]; node; node = node->next)
                add_rule_raw(db, src, tgt, (struct class_datum *)node->datum,
                             perm, effect, invert);
        }
    } else {
        struct avtab_key key;
        struct avtab_node *node;

        key.source_type = src->value;
        key.target_type = tgt->value;
        key.target_class = cls->value;
        key.specified = effect;
        node = km_get_avtab_node(db, &key);
        if (!node)
            return;
        if (invert) {
            if (perm)
                node->datum.u.data &= ~(1U << (perm->value - 1));
            else
                node->datum.u.data = 0U;
        } else {
            if (perm)
                node->datum.u.data |= 1U << (perm->value - 1);
            else
                node->datum.u.data = ~0U;
        }
    }
}

static bool add_rule(struct policydb *db, const char *s, const char *t,
                     const char *c, const char *p, int effect, bool invert)
{
    struct type_datum *src = NULL, *tgt = NULL;
    struct class_datum *cls = NULL;
    struct perm_datum *perm = NULL;

    if (s) {
        src = km_symtab_search(&db->p_types, s);
        if (!src) {
            ksu_log("R1 rule: source type %s missing\n", s);
            return false;
        }
    }
    if (t) {
        tgt = km_symtab_search(&db->p_types, t);
        if (!tgt) {
            ksu_log("R1 rule: target type %s missing\n", t);
            return false;
        }
    }
    if (c) {
        cls = km_symtab_search(&db->p_classes, c);
        if (!cls) {
            ksu_log("R1 rule: class %s missing\n", c);
            return false;
        }
    }
    if (p) {
        if (!cls) {
            ksu_log("R1 rule: no class for perm %s\n", p);
            return false;
        }
        perm = km_symtab_search(&cls->permissions, p);
        if (!perm && cls->comdatum)
            perm = km_symtab_search(&cls->comdatum->permissions, p);
        if (!perm) {
            ksu_log("R1 rule: perm %s missing in %s\n", p, c);
            return false;
        }
    }
    add_rule_raw(db, src, tgt, cls, perm, effect, invert);
    return true;
}

/* ---------------- public API ---------------- */

/*
 * Route 3 support: switch the whole policy between permissive and the
 * previous state.  The current permissive map is snapshotted on the first
 * permissive=0 so that setenforce 1 restores exactly what was there before
 * (route 1's own permissive set).  Called with policy_rwlock held.
 */
static struct ebitmap ksu_saved_permissive;
static bool ksu_permissive_saved;

bool ksu_apply_permissive_toggle(struct policydb *db, bool permissive)
{
    if (!db)
        return false;
    if (permissive) {
        if (!ksu_permissive_saved) {
            ksu_saved_permissive.node = km_ebitmap_copy_chain(db->permissive_map.node);
            if (db->permissive_map.node && !ksu_saved_permissive.node)
                return false;
            ksu_saved_permissive.highbit = db->permissive_map.highbit;
            ksu_permissive_saved = true;
        }
        if (!km_ebitmap_set_all(&db->permissive_map, db->p_types.nprim))
            return false;
        return true;
    }
    if (!ksu_permissive_saved)
        return true;
    {
        struct ebitmap_node *restored = km_ebitmap_copy_chain(ksu_saved_permissive.node);

        if (ksu_saved_permissive.node && !restored)
            return false;
        db->permissive_map.node = restored;
        db->permissive_map.highbit = ksu_saved_permissive.highbit;
    }
    return true;
}

struct selinux_policy *ksu_dup_sepolicy(struct selinux_policy *old_pol)
{
    (void)old_pol;
    return NULL;
}

void ksu_destroy_sepolicy(struct selinux_policy *orig)
{
    (void)orig;
}

bool ksu_type(struct policydb *db, const char *name, const char *attr)
{
    return add_type(db, name, false) && add_typeattribute(db, name, attr);
}

bool ksu_attribute(struct policydb *db, const char *name)
{
    return add_type(db, name, true);
}

bool ksu_permissive(struct policydb *db, const char *type)
{
    return set_type_state(db, type, true);
}

bool ksu_enforce(struct policydb *db, const char *type)
{
    return set_type_state(db, type, false);
}

bool ksu_typeattribute(struct policydb *db, const char *type, const char *attr)
{
    return add_typeattribute(db, type, attr);
}

bool ksu_exists(struct policydb *db, const char *type)
{
    return km_symtab_search(&db->p_types, type) != NULL;
}

int ksu_type_is_original(struct policydb *db, u32 policy_generation, u32 type_value)
{
    (void)db;
    (void)policy_generation;
    (void)type_value;
    return -1;
}

bool ksu_set_original_types(struct policydb *db, struct policydb *orig_db, u32 policy_generation)
{
    (void)db;
    (void)orig_db;
    (void)policy_generation;
    return false;
}

bool ksu_advance_original_types(struct policydb *db, struct policydb *old_db, u32 old_policy_generation,
                                u32 policy_generation)
{
    (void)db;
    (void)old_db;
    (void)old_policy_generation;
    (void)policy_generation;
    return false;
}

bool ksu_allow(struct policydb *db, const char *src, const char *tgt, const char *cls, const char *perm)
{
    return add_rule(db, src, tgt, cls, perm, AVTAB_ALLOWED, false);
}

bool ksu_deny(struct policydb *db, const char *src, const char *tgt, const char *cls, const char *perm)
{
    return add_rule(db, src, tgt, cls, perm, AVTAB_ALLOWED, true);
}

bool ksu_auditallow(struct policydb *db, const char *src, const char *tgt, const char *cls, const char *perm)
{
    return add_rule(db, src, tgt, cls, perm, AVTAB_AUDITALLOW, false);
}

bool ksu_dontaudit(struct policydb *db, const char *src, const char *tgt, const char *cls, const char *perm)
{
    return add_rule(db, src, tgt, cls, perm, AVTAB_AUDITDENY, false);
}

bool ksu_allowxperm(struct policydb *db, const char *src, const char *tgt, const char *cls, const char *range)
{
    (void)db; (void)src; (void)tgt; (void)cls; (void)range;
    return false;
}

bool ksu_auditallowxperm(struct policydb *db, const char *src, const char *tgt, const char *cls, const char *range)
{
    (void)db; (void)src; (void)tgt; (void)cls; (void)range;
    return false;
}

bool ksu_dontauditxperm(struct policydb *db, const char *src, const char *tgt, const char *cls, const char *range)
{
    (void)db; (void)src; (void)tgt; (void)cls; (void)range;
    return false;
}

bool ksu_type_transition(struct policydb *db, const char *src, const char *tgt, const char *cls,
                         const char *def, const char *obj)
{
    (void)db; (void)src; (void)tgt; (void)cls; (void)def; (void)obj;
    return false;
}

bool ksu_type_change(struct policydb *db, const char *src, const char *tgt, const char *cls, const char *def)
{
    (void)db; (void)src; (void)tgt; (void)cls; (void)def;
    return false;
}

bool ksu_type_member(struct policydb *db, const char *src, const char *tgt, const char *cls, const char *def)
{
    (void)db; (void)src; (void)tgt; (void)cls; (void)def;
    return false;
}

bool ksu_genfscon(struct policydb *db, const char *fs_name, const char *path, const char *ctx)
{
    (void)db; (void)fs_name; (void)path; (void)ctx;
    return false;
}
