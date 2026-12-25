# 练习 swtch：换一种存法。现场不存在栈上，存在一个结构里：
#
#   struct context { uint32_t ra, sp, s[12]; };          // s[0] 是 s0 …… s[11] 是 s11
#   void swtch(struct context *from, const struct context *to);
#
# 把现在的寄存器存进 *from，从 *to 取回另一套，返回到那一套的 ra。
# 现在只存了 ra 和 s0，跑不对。补全它。栈上一个字也不许写。
        .text
        .globl  swtch
swtch:
        sw      ra,  0(a0)
        sw      s0,  8(a0)
        # TODO
        lw      ra,  0(a1)
        lw      s0,  8(a1)
        # TODO
        ret
