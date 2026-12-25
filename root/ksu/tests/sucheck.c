#include <stdio.h>
#include <unistd.h>
#include <errno.h>
#include <sys/stat.h>
#include <fcntl.h>
#include <sys/syscall.h>

int main(void)
{
    errno = 0;
    int r = access("/system/bin/su", X_OK);
    printf("access=%d errno=%d\n", r, errno);
    struct stat st;
    errno = 0;
    r = stat("/system/bin/su", &st);
    printf("stat=%d errno=%d mode=%o uid=%d gid=%d size=%lld\n", r, errno,
           (unsigned)st.st_mode, (int)st.st_uid, (int)st.st_gid, (long long)st.st_size);
    errno = 0;
    r = faccessat(AT_FDCWD, "/system/bin/su", X_OK, 0);
    printf("faccessat=%d errno=%d\n", r, errno);
    return 0;
}
