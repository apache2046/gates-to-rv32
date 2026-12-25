// 一个小解释器：取出一条字节码，switch 到它的处理代码，如此往复。
// switch 编译成“查表 + 间接跳转”，每次跳去哪里由数据决定：BTB 只记得上一次的目标。
#include "rt.h"

enum { PUSH, ADD, SUB, DUP, SWAP, JNZ, DROP, MUL3, HALT };
// 程序：n = 400；s = 0；do { s += n; s = s * 3 - n; n -= 1; } while (n);  栈里从下到上是 s、n
static const int8_t program[] = {
    PUSH, 0, PUSH, 100, DUP, ADD, DUP, ADD,                         // s = 0，n = 100 × 2 × 2
    /* 8 */ SWAP, PUSH, 0, ADD, MUL3, SWAP, PUSH, 1, SUB, DUP, JNZ, 8, DROP, HALT,
};

static uint32_t __attribute__((noinline)) run(const int8_t *code, uint32_t seed) {
    uint32_t stack[16] = {seed}, *sp = stack;                       // sp 指向栈顶
    for (const int8_t *pc = code;;) {
        switch (*pc++) {
        case PUSH: *++sp = (uint32_t)(int32_t)*pc++; break;
        case ADD:  sp--; sp[0] += sp[1]; break;
        case SUB:  sp--; sp[0] -= sp[1]; break;
        case DUP:  sp[1] = sp[0]; sp++; break;
        case SWAP: { const uint32_t t = sp[0]; sp[0] = sp[-1]; sp[-1] = t; break; }
        case JNZ:  { const int to = *pc++; if (*sp--) pc = code + to; break; }
        case DROP: sp--; break;
        case MUL3: sp[0] = sp[0] + (sp[0] << 1) + 1; break;
        default:   return sp[0];
        }
    }
}

int main(void) {
    uint32_t want = 0;
    for (int i = 0; i < 400; i++) want = want * 3 + 1;
    rt_start();
    const uint32_t got = run(program, 7);
    rt_stop();
    return got != want;
}
