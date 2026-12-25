#include <linux/version.h>
#include <linux/fs.h>
#include <linux/seccomp.h>
#include "infra/seccomp_cache.h"

/* 4.14: struct seccomp_filter has no action_cache bitmap -> no-op */
void ksu_seccomp_clear_cache(struct seccomp_filter *filter, int nr)
{
    (void)filter;
    (void)nr;
}

void ksu_seccomp_allow_cache(struct seccomp_filter *filter, int nr)
{
    (void)filter;
    (void)nr;
}
