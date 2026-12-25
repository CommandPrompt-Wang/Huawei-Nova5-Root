#include <linux/types.h>
#include <linux/uaccess.h>
#include "klog.h" // IWYU pragma: keep
#include "selinux/selinux.h"

struct selinux_policy;
struct selinux_policy *backup_sepolicy;

/* 4.14: SELinux policy swap/rule editing is stubbed (no selinux_state). */
void apply_kernelsu_rules(void)
{
    pr_info("ksu: apply_kernelsu_rules: sepolicy editing disabled on 4.14\n");
}

int handle_sepolicy(void __user *user_data, u64 data_len)
{
    (void)user_data;
    (void)data_len;
    return -ENOSYS;
}
