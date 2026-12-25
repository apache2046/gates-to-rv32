// lines.c —— 数一数文件里有几个换行符：/root/lines 文件名
//
// 不能用 C 标准库，只能直接向内核提要求。../user/sys.h 里有 syscall3 和 print，还缺的编号：
//     openat = 56   syscall3(56, -100, (long)路径, 0)    只读打开；返回文件的编号，负数是出错
//     close  = 57   syscall3(57, 编号, 0, 0)
//     read   = 63   syscall3(63, 编号, (long)缓冲区, 最多几个字节)   返回真的读到几个，0 = 到头了，负数是出错
// 要求：
//     成功时打印一行，只有一个数，返回 0；打不开或者读出错时，打印的内容不限，返回 1
//     文件可能比内存里的缓冲区大得多；一次 read 给的字节可能比你要的少，这不等于到头了
//     栈一共只有 8 KiB，没有 MMU，也就没有人在栈溢出时拦住你
#include "../user/sys.h"

int main(int argc, char **argv)
{
    (void)argc, (void)argv;
    print("0\n");
    return 0;
}
