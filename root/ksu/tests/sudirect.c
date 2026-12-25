#include <stdio.h>
#include <unistd.h>
#include <errno.h>

int main(void)
{
    char *const argv[] = { "su", "-c", "id", NULL };
    char *const envp[] = { "PATH=/system/bin:/system/xbin", NULL };
    errno = 0;
    execve("/system/bin/su", argv, envp);
    printf("execve failed errno=%d\n", errno);
    return 1;
}
