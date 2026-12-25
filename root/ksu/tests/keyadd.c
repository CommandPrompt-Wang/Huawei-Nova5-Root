#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sys/syscall.h>
#include <fcntl.h>
#include <errno.h>

int main(int argc, char **argv)
{
    if (argc < 2) { printf("usage: keyadd <ring_serial>\n"); return 1; }
    int fd = open("/data/local/tmp/cert.der", O_RDONLY);
    if (fd < 0) { printf("open cert err %d\n", errno); return 1; }
    static char buf[8192];
    int n = (int)read(fd, buf, sizeof(buf));
    close(fd);
    if (n <= 0) { printf("read err\n"); return 1; }
    long ring = atol(argv[1]);
    long r = syscall(__NR_add_key, "asymmetric", "ksu", buf, (size_t)n, ring);
    printf("add_key ret=%ld errno=%d\n", r, errno);
    return 0;
}
