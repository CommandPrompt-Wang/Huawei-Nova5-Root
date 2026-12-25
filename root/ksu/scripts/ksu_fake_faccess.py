import os

p = "/home/commandprompt/k414-mod/ksu/feature/sucompat.c"
s = open(p).read()

old = '''long ksu_handle_faccessat_sucompat(int orig_nr, struct pt_regs *regs)
{
    const char __user **filename_user, *orig_filename;
    long ret;
    const struct cred *old_cred;
'''
new = '''long ksu_handle_faccessat_sucompat(int orig_nr, struct pt_regs *regs)
{
    const char __user **filename_user;
    const struct cred *old_cred;
'''
if old in s:
    s = s.replace(old, new, 1)
    print("decl replaced")
else:
    print("decl MISS")

old2 = '''        if (is_ksud_exists()) {
            pr_info("faccessat su->ksud!\\n");
            orig_filename = *filename_user;
            *filename_user = ksud_user_path();
            ret = ksu_syscall_call(orig_nr, regs);
            revert_creds(old_cred);
            *filename_user = orig_filename;
            return ret;
        } else {
'''
new2 = '''        if (is_ksud_exists()) {
            /* The shell's execvp does an access(X_OK) check before execve.
             * /system/bin/su is a bind mount of ksud labeled adb_data_file,
             * which SELinux does not let the shell execute, so access() fails
             * and execve is never called (and the execve sucompat hook never
             * runs).  Report success here; the following execve is redirected
             * to ksud by ksu_handle_execve_sucompat(). */
            pr_info("faccessat su->ksud (fake ok)!\\n");
            revert_creds(old_cred);
            return 0;
        } else {
'''
if old2 in s:
    s = s.replace(old2, new2, 1)
    print("body replaced")
else:
    print("body MISS")

open(p, "w").write(s)
