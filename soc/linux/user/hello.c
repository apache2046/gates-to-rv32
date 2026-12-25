// hello.c —— 自己写的程序，跑在自己的处理器上的 Linux 里。
#include "sys.h"

struct uname { char sysname[65], node[65], release[65], version[65], machine[65], domain[65]; };

int main(int argc, char **argv)
{
    struct uname u;
    syscall3(SYS_uname, (long)&u, 0, 0);
    print("你好，我是第 %d 号进程 %s，脚下是 %s %s（%s）\n",
          (int)syscall3(SYS_getpid, 0, 0, 0), argc ? argv[0] : "?", u.sysname, u.release, u.machine);

    // 没有 MMU，也没有 PMP：内核的内存对谁都不设防。内核映像的头部里写着 RISCV 这五个字母
    const char *kernel = (const char *)0x80000030;
    print("内核的 0x80000030 处写着 %c%c%c%c%c\n",
          kernel[0], kernel[1], kernel[2], kernel[3], kernel[4]);
    return 0;
}
