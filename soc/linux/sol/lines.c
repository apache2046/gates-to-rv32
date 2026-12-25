// lines.c —— 数一数文件里有几个换行符：/root/lines 文件名
#include "../user/sys.h"

enum { SYS_openat = 56, SYS_close = 57, AT_FDCWD = -100 };      // −100：相对路径从当前目录算起

int main(int argc, char **argv)
{
    static char buf[4096];                      // 放在 .bss 里，不占那 8 KiB 的栈
    if (argc != 2) return 1;
    const long fd = syscall3(SYS_openat, AT_FDCWD, (long)argv[1], 0);
    if (fd < 0) {
        print("打不开 %s：错误 %d\n", argv[1], (int)-fd);
        return 1;
    }
    unsigned lines = 0;
    long got;                                   // 给多少算多少，直到返回 0
    while ((got = syscall3(SYS_read, fd, (long)buf, sizeof buf)) > 0)
        for (long i = 0; i < got; i++) lines += buf[i] == '\n';
    syscall3(SYS_close, fd, 0, 0);
    if (got < 0) return 1;
    print("%d\n", (int)lines);
    return 0;
}
