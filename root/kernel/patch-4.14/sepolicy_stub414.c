#include <linux/types.h>
#include "selinux/sepolicy.h"

/* 4.14: SELinux policydb internals differ; sepolicy editing is stubbed. */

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
    (void)db; (void)name; (void)attr;
    return false;
}

bool ksu_attribute(struct policydb *db, const char *name)
{
    (void)db; (void)name;
    return false;
}

bool ksu_permissive(struct policydb *db, const char *type)
{
    (void)db; (void)type;
    return false;
}

bool ksu_enforce(struct policydb *db, const char *type)
{
    (void)db; (void)type;
    return false;
}

bool ksu_typeattribute(struct policydb *db, const char *type, const char *attr)
{
    (void)db; (void)type; (void)attr;
    return false;
}

bool ksu_exists(struct policydb *db, const char *type)
{
    (void)db; (void)type;
    return false;
}

int ksu_type_is_original(struct policydb *db, u32 policy_generation, u32 type_value)
{
    (void)db; (void)policy_generation; (void)type_value;
    return -1;
}

bool ksu_set_original_types(struct policydb *db, struct policydb *orig_db, u32 policy_generation)
{
    (void)db; (void)orig_db; (void)policy_generation;
    return false;
}

bool ksu_advance_original_types(struct policydb *db, struct policydb *old_db, u32 old_policy_generation,
                                u32 policy_generation)
{
    (void)db; (void)old_db; (void)old_policy_generation; (void)policy_generation;
    return false;
}

bool ksu_allow(struct policydb *db, const char *src, const char *tgt, const char *cls, const char *perm)
{
    (void)db; (void)src; (void)tgt; (void)cls; (void)perm;
    return false;
}

bool ksu_deny(struct policydb *db, const char *src, const char *tgt, const char *cls, const char *perm)
{
    (void)db; (void)src; (void)tgt; (void)cls; (void)perm;
    return false;
}

bool ksu_auditallow(struct policydb *db, const char *src, const char *tgt, const char *cls, const char *perm)
{
    (void)db; (void)src; (void)tgt; (void)cls; (void)perm;
    return false;
}

bool ksu_dontaudit(struct policydb *db, const char *src, const char *tgt, const char *cls, const char *perm)
{
    (void)db; (void)src; (void)tgt; (void)cls; (void)perm;
    return false;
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

bool ksu_type_transition(struct policydb *db, const char *src, const char *tgt, const char *cls, const char *def,
                         const char *obj)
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
