#include <stdio.h>
#include <sys/syscall.h>
#include <unistd.h>
#include <errno.h>

int main(void)
{
    int fd = -1;
    errno = 0;
    long r = syscall(__NR_reboot, 0xDEADBEEF, 0xCAFEBABE, 0, &fd);
    printf("reboot-magic ret=%ld errno=%d fd=%d\n", r, errno, fd);
    if (fd >= 0) {
        char path[64], buf[128];
        snprintf(path, sizeof(path), "/proc/self/fd/%d", fd);
        ssize_t n = readlink(path, buf, sizeof(buf) - 1);
        if (n > 0) { buf[n] = 0; printf("fd target: %s\n", buf); }
    }
    return 0;
}
