// init.c —— Linux 里的第 1 号进程：挂上几个文件系统，在控制台上摆一个登录提示符，有人登录完走了就再摆一个，要关机的时候关机。
//
// 这份内核自带的 init 是 BusyBox。没有 MMU 的机器上，每个进程都要一整块连续的内存装自己的程序，BusyBox 一份要 700 KB，
// 而且没有别的地方可以共用。64 MiB 的机器不在乎；8 MiB 的 G1 上，init、shell、正在执行的命令三份就是 2.1 MB，开机都开不完。
// 第 1 号进程一直都在，所以换掉它最划算：这一个只有几 KB。
#include "sys.h"

enum { SYS_dup3 = 24, SYS_ioctl = 29, SYS_mount = 40, SYS_openat = 56, SYS_close = 57, SYS_sync = 81, SYS_waitid = 95, SYS_kill = 129, SYS_rt_sigaction = 134,
       SYS_reboot = 142, SYS_setsid = 157, SYS_sethostname = 161, SYS_clone = 220, SYS_execve = 221 };
enum { SIGKILL = 9, SIGUSR1 = 10, SIGUSR2 = 12, SIGTERM = 15, SIGCHLD = 17 };

static long syscall6(long number, long a, long b, long c, long d, long e, long f)
{
    register long a0 __asm__("a0") = a, a1 __asm__("a1") = b, a2 __asm__("a2") = c, a3 __asm__("a3") = d, a4 __asm__("a4") = e, a5 __asm__("a5") = f;
    register long a7 __asm__("a7") = number;
    __asm__ volatile("ecall" : "+r"(a0) : "r"(a1), "r"(a2), "r"(a3), "r"(a4), "r"(a5), "r"(a7) : "memory");
    return a0;
}

// ── 信号 ── BusyBox 的 poweroff、reboot、halt 不自己动手，只给 1 号进程送一个信号
static volatile int wanted;                             // 送给 reboot 系统调用的数，0 = 没有人要关机
static void on_signal(int n)
{
    wanted = n == SIGTERM ? 0x01234567 : n == SIGUSR1 ? (int)0xcdef0123 : 0x4321fedc;      // 重启、停住、断电
}

static void watch(int n)
{
    struct { void (*handler)(int); unsigned long flags; unsigned long mask[2]; } act = {on_signal, 0, {0, 0}};
    syscall6(SYS_rt_sigaction, n, (long)&act, 0, 8, 0, 0);
}

// ── 起一个进程 ── 没有 MMU 就没有 fork：子进程借用我们的内存和栈，等它 execve 换上自己的程序，我们才醒过来
static int start(const char *path, char *const argv[], char *const envp[])
{
    const long pid = syscall6(SYS_clone, 0x4000 | 0x100 | SIGCHLD, 0, 0, 0, 0, 0);        // CLONE_VFORK | CLONE_VM
    if (pid)
        return (int)pid;
    syscall3(SYS_setsid, 0, 0, 0);                      // 自成一组，控制台归它：这样 Ctrl-C 才送得到它的命令
    const long fd = syscall6(SYS_openat, -100, (long)"/dev/console", 2, 0, 0, 0);
    for (int i = 0; i < 3; i++)
        syscall3(SYS_dup3, fd, i, 0);
    syscall3(SYS_ioctl, 0, 0x540e, 1);                  // TIOCSCTTY
    const unsigned short size[4] = {25, 80, 0, 0};      // 我们的屏幕是 25 行 80 列，vi、less 会来问
    syscall3(SYS_ioctl, 0, 0x5414, (long)size);         // TIOCSWINSZ
    syscall3(SYS_execve, (long)path, (long)argv, (long)envp);
    print("init: cannot run %s\n", path);
    syscall3(SYS_exit, 127, 0, 0);
    return 0;
}

static void mount(const char *type, const char *where)
{
    const long r = syscall6(SYS_mount, (long)type, (long)where, (long)type, 0, 0, 0);
    if (r)
        print("init: mount %s on %s: error %d\n", type, where, (int)-r);
}

// 没有 MMU 的内核分内存，只能给 2 的幂那么大的连续一块。BusyBox 要 696 KiB，内核切一块 1 MiB 的给它，再把用不着的尾巴还回去。
// 尾巴马上被别的小东西占住，等 BusyBox 走了，这 1 MiB 就再也拼不起来：开机不久，空着 3.4 MB，却没有一块够装 BusyBox。
// 写一个 0 进去，让它不要切尾巴。每个进程多占 300 KB，换来大块的始终是大块
static void keep_blocks_whole(void)
{
    const long fd = syscall6(SYS_openat, -100, (long)"/proc/sys/vm/nr_trim_pages", 1, 0, 0, 0);
    if (syscall3(SYS_write, fd, (long)"0", 1) != 1)
        print("init: cannot set nr_trim_pages\n");
    syscall3(SYS_close, fd, 0, 0);
}

int main(void)
{
    static char *const envp[] = {"PATH=/bin:/sbin:/usr/bin:/usr/sbin", "HOME=/root", "TERM=vt100", 0};
    static char *const getty[] = {"/sbin/getty", "-L", "console", "0", "vt100", 0};
    mount("devtmpfs", "/dev");
    mount("proc", "/proc");
    mount("sysfs", "/sys");
    mount("tmpfs", "/tmp");
    keep_blocks_whole();
    syscall3(SYS_sethostname, (long)"g1", 2, 0);
    watch(SIGUSR1);
    watch(SIGUSR2);
    watch(SIGTERM);
    int child = start(getty[0], getty, envp);
    while (!wanted) {
        int info[32];                                   // siginfo_t，第 3 个字是谁死了
        const long r = syscall6(SYS_waitid, 0, 0, (long)info, 4, 0, 0);                    // P_ALL，WEXITED：等随便哪个孩子
        if (r == 0 && info[3] == child)
            child = start(getty[0], getty, envp);
    }
    print("init: shutting down\n");
    syscall3(SYS_kill, -1, SIGTERM, 0);
    syscall3(SYS_kill, -1, SIGKILL, 0);
    syscall3(SYS_sync, 0, 0, 0);
    syscall6(SYS_reboot, (long)0xfee1dead, 672274793, wanted, 0, 0, 0);
    for (;;) { }
}
