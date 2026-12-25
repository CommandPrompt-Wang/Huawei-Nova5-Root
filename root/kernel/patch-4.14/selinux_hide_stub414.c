#include "feature/selinux_hide.h"
#include "klog.h" // IWYU pragma: keep

/* 4.14: selinux_hide depends on newer selinux_state / selinux_policy. */
void ksu_selinux_hide_init(void)
{
    pr_info("ksu: selinux_hide disabled on 4.14\n");
}

void ksu_selinux_hide_exit(void)
{
}

void ksu_selinux_hide_drop_backup_if_unused(void)
{
}

void ksu_selinux_hide_handle_second_stage(void)
{
}

void ksu_selinux_hide_handle_post_fs_data(void)
{
}
