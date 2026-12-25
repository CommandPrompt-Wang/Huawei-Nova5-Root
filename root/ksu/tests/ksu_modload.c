#include <stdio.h>
#include <unistd.h>
#include <errno.h>
#include <fcntl.h>
#include <string.h>
#include <sys/syscall.h>

struct cap_hdr { unsigned int version; int pid; };
struct cap_data { unsigned int effective, permitted, inheritable; };

int main(int argc, char **argv)
{
    const char *path = argc > 1 ? argv[1] : "/data/local/tmp/kernelsu_signed.ko";
    struct cap_hdr hdr = { 0x20080522, 0 };
    struct cap_data data[2];
    memset(data, 0, sizeof(data));
    long cr = syscall(__NR_capget, &hdr, data);
    printf("capget ret=%ld errno=%d eff=%08x perm=%08x inh=%08x\n",
           cr, errno, data[0].effective, data[0].permitted, data[0].inheritable);
    errno = 0;
    int fd = open(path, O_RDONLY);
    printf("open %s fd=%d errno=%d\n", path, fd, errno);
    if (fd < 0) return 1;
    errno = 0;
    long r = syscall(273, fd, "", 0);
    printf("finit_module ret=%ld errno=%d\n", r, errno);
    return 0;
}
