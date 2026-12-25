// 检查练习 swtch：三个任务轮流运行，每个人在换人前后都核对自己的 12 个 s 寄存器和 sp，再看有没有写到不该写的地方。
#include "lib.h"

struct context { uint32_t ra, sp, s[12]; };
void swtch(struct context *from, const struct context *to);

enum { TASKS = 3, WORDS = 256, ROUNDS = 5, GUARD = 0x5afe5afe };
static struct { uint32_t before; struct context c; uint32_t after; } box[TASKS + 1];      // 最后一个是 main 的
static uint32_t stacks[TASKS][WORDS] __attribute__((aligned(16)));
static int me;                                          // 谁在运行
static uint32_t turns;

static void fail(const char *what, uint32_t got, uint32_t want)
{
    printf("FAIL  swtch: task %d: %s is 0x%08x, should be 0x%08x\n", me, what, got, want);
    exit(1);
}

// 把 s0 – s11 填成 tag + 编号，换出去；回来以后把它们抄到 seen 里，再恢复成调用者的。C 语言管不到具体的寄存器，只能用汇编
void probe(uint32_t tag, struct context *from, const struct context *to, uint32_t *seen);
__asm__(".text\n"
        "probe:  addi sp, sp, -64\n"
        "        sw ra, 0(sp)\n sw s0, 4(sp)\n sw s1, 8(sp)\n sw s2, 12(sp)\n sw s3, 16(sp)\n sw s4, 20(sp)\n sw s5, 24(sp)\n"
        "        sw s6, 28(sp)\n sw s7, 32(sp)\n sw s8, 36(sp)\n sw s9, 40(sp)\n sw s10, 44(sp)\n sw s11, 48(sp)\n sw a3, 52(sp)\n"
        "        addi s0, a0, 0\n addi s1, a0, 1\n addi s2, a0, 2\n addi s3, a0, 3\n addi s4, a0, 4\n addi s5, a0, 5\n"
        "        addi s6, a0, 6\n addi s7, a0, 7\n addi s8, a0, 8\n addi s9, a0, 9\n addi s10, a0, 10\n addi s11, a0, 11\n"
        "        mv a0, a1\n mv a1, a2\n call swtch\n"
        "        lw a3, 52(sp)\n sw sp, 48(a3)\n"
        "        sw s0, 0(a3)\n sw s1, 4(a3)\n sw s2, 8(a3)\n sw s3, 12(a3)\n sw s4, 16(a3)\n sw s5, 20(a3)\n"
        "        sw s6, 24(a3)\n sw s7, 28(a3)\n sw s8, 32(a3)\n sw s9, 36(a3)\n sw s10, 40(a3)\n sw s11, 44(a3)\n"
        "        lw ra, 0(sp)\n lw s0, 4(sp)\n lw s1, 8(sp)\n lw s2, 12(sp)\n lw s3, 16(sp)\n lw s4, 20(sp)\n lw s5, 24(sp)\n"
        "        lw s6, 28(sp)\n lw s7, 32(sp)\n lw s8, 36(sp)\n lw s9, 40(sp)\n lw s10, 44(sp)\n lw s11, 48(sp)\n"
        "        addi sp, sp, 64\n ret\n");

static void task(void)
{
    static const char *const name[12] = {"s0", "s1", "s2", "s3", "s4", "s5", "s6", "s7", "s8", "s9", "s10", "s11"};
    const int id = me;
    uint32_t seen[13];
    for (uint32_t round = 0; round < ROUNDS; round++) {
        const uint32_t tag = 0x1000 * (id + 1) + 0x100 * round;
        const int next = (id + 1) % TASKS;
        me = next;
        probe(tag, &box[id].c, &box[next].c, seen);
        if (me != id) {
            printf("FAIL  swtch: it is task %d's turn, but these are the local variables of task %d. Whose stack is this?\n", me, id);
            exit(1);
        }
        for (int i = 0; i < 12; i++)
            if (seen[i] != tag + i)
                fail(name[i], seen[i], tag + i);
        if (seen[12] < (uint32_t)stacks[id] || seen[12] >= (uint32_t)(stacks[id] + WORDS))
            fail("sp", seen[12], (uint32_t)(stacks[id] + WORDS));
        turns++;
    }
    me = TASKS;
    swtch(&box[id].c, &box[TASKS].c);                   // 第一个做完的人回 main
}

static void once(void)                                  // 换出去的人，栈上不该多出东西
{
    swtch(&box[0].c, &box[TASKS].c);
}

int main(void)
{
    static uint32_t quiet[64] __attribute__((aligned(16)));
    for (int i = 0; i <= TASKS; i++)
        box[i].before = box[i].after = GUARD;
    // 先看它碰不碰栈
    for (int i = 0; i < 64; i++)
        quiet[i] = GUARD;
    box[0].c = (struct context){.ra = (uint32_t)once, .sp = (uint32_t)(quiet + 64)};
    swtch(&box[TASKS].c, &box[0].c);
    for (int i = 0; i < 32; i++)
        if (quiet[i] != GUARD) {
            printf("FAIL  swtch: it wrote to the stack\n");
            return 1;
        }
    for (int i = 0; i < TASKS; i++)
        box[i].c = (struct context){.ra = (uint32_t)task, .sp = (uint32_t)(stacks[i] + WORDS)};
    me = 0;
    swtch(&box[TASKS].c, &box[0].c);
    for (int i = 0; i <= TASKS; i++)
        if (box[i].before != GUARD || box[i].after != GUARD) {
            printf("FAIL  swtch: it wrote outside struct context\n");
            return 1;
        }
    if (turns < TASKS * (ROUNDS - 1)) {
        printf("FAIL  swtch: only %u turns\n", turns);
        return 1;
    }
    printf("%d tasks, %u switches, every register came back\n", TASKS, turns);
    return 0;
}
