// randprog.h —— 随机程序生成器：直接产生机器码。
//
// 纯随机的机器码没有用：几条之内就会跳飞、陷进死循环。这里产生的是“有结构的随机”，
// 保证一定能走到结尾：
//   · 程序是一串“小段”，每段一种情形（运算、访存、分支、调用、自修改代码、切换特权级……），
//     权重随机；
//   · 分支和跳转只往后面的段跳；往回跳只有次数固定的循环；函数只调用已经生成好的函数；
//   · 有几个寄存器专门留着（下面的表），随机指令不写它们；
//   · 出了异常就进 handler，跳过那一条接着走；跳去坏地址之前，先把“回来的地方”存好。
// 结果对不对由逐条对照判断，生成器只负责把处理器带进各种角落。
#pragma once
#include <algorithm>
#include <cstdlib>

#include "busmodel.h"
#include "rv32.h"

struct RandomProgram {
    // 寄存器的分工。sp、s0、s1 指向数据区里的三处（隔 4 KiB 的倍数，落在 cache 的同一组里）；
    // gp 是循环计数器；tp 指向 handler 存寄存器的地方。随机指令不写这五个
    enum : uint32_t {
        ZERO = 0, RA = 1, SP = 2, GP = 3, TP = 4, T0 = 5, T1 = 6, T2 = 7, S0 = 8, S1 = 9, A7 = 17
    };

    // 存储器怎样用。处理器复位后从 base 开始执行，下面的都是相对 base 的偏移。
    // base 一般是 0x8000_0000，这时它前面那段 WINDOW 的地址最高位是 0：处理器不 cache 它，
    // 也不许试探着取，和直接在 flash 里执行一样。主程序、函数都可能放在那里。
    // base 也可以小于 0x8000_0000：整个程序都在 uncached 区里运行
    static constexpr uint32_t WINDOW = 0x20000;             // base 前面有多少；最后 4 KiB 放数据
    static constexpr uint32_t SIZE = 0x40000;               // base 后面有多少
    static constexpr uint32_t HANDLER = 0x100, SAVE = 0x300, CODE = 0x400, FUNCS = 0x14000;
    static constexpr uint32_t DATA = 0x20000;
    static constexpr uint32_t WINDOW_FUNCS = 0xc000;        // 窗口里的函数：base 前面这么多
    // 测试台自己的设备：写 +0 撤掉中断请求；别的地方读出随机数。
    // 写 QUIET + 4n 也能撤掉第 n 号中断：这个地址不用准备寄存器，一条 sw x0 就够了
    static constexpr uint32_t DEV = 0x30000000, QUIET = 0x400;

    struct Options {
        uint32_t base = 0x80000000;
        bool m = true, a = true, c = true, u = true;
        bool irq = false;                   // 有随机中断（才允许 wfi）
        bool holes = true;                  // 允许往不存在的地址写（缓冲着的写没法精确报错）
        bool every_kind = false;            // 主程序换成：每种 32 位指令各来一遍，都跨在两个字上
        int length = 400;                   // 主程序大约几段
        std::vector<uint32_t> custom;       // 合法的自定义指令：funct7 << 25 | funct3 << 12
    };

    RandomProgram(uint64_t seed, const Options& o)
        : opt(o), base(o.base), rng(seed), ram(WINDOW + SIZE) { build(); }
    std::vector<uint8_t> image() const { return ram; }      // 第一个字节的地址是 base - WINDOW

private:
    const Options opt;
    const uint32_t base;
    Rng rng;
    std::vector<uint8_t> ram;
    uint32_t at = 0;                                        // 下一条指令放在哪里
    std::vector<uint32_t> labels;                           // 每一段的开头
    struct Fix { enum { BRANCH, JAL, C_J, C_BEQZ, LA } kind; uint32_t where, label; };
    std::vector<Fix> fixes;                                 // 目标还没有生成出来的，最后再填
    bool in_function = false, in_loop = false;
    std::vector<uint32_t> functions;                        // 已经生成好的函数的入口
    double w_mem = 1, w_cf = 1, w_sys = 1, w_md = 1, w_amo = 1, w_hot = 0.6;

    // ───────────────────────── 放机器码 ─────────────────────────
    uint8_t& byte(uint32_t addr) { return ram[addr - (base - WINDOW)]; }
    void patch16(uint32_t where, uint32_t v) {
        byte(where) = uint8_t(v), byte(where + 1) = uint8_t(v >> 8);
    }
    void patch(uint32_t where, uint32_t v) { patch16(where, v), patch16(where + 2, v >> 16); }
    void put16(uint32_t v) { patch16(at, v), at += 2; }
    void put32(uint32_t v) { patch(at, v), at += 4; }
    uint32_t hole() { put32(0); return at - 4; }            // 空出一条指令的位置，以后再填
    uint32_t word(uint32_t where) {
        uint32_t v = 0;
        for (uint32_t i = 4; i-- > 0;) v = v << 8 | byte(where + i);
        return v;
    }

    // 各种格式。偏移量是负数时，照 32 位补码传进来
    static uint32_t R(uint32_t f7, uint32_t rs2, uint32_t rs1, uint32_t f3, uint32_t rd,
                      uint32_t op = OP_REG) {
        return f7 << 25 | rs2 << 20 | rs1 << 15 | f3 << 12 | rd << 7 | op;
    }
    static uint32_t I(uint32_t imm, uint32_t rs1, uint32_t f3, uint32_t rd, uint32_t op = OP_IMM) {
        return imm << 20 | rs1 << 15 | f3 << 12 | rd << 7 | op;
    }
    static uint32_t S(uint32_t imm, uint32_t rs2, uint32_t rs1, uint32_t f3) {
        return bits(imm, 11, 5) << 25 | rs2 << 20 | rs1 << 15 | f3 << 12
            | bits(imm, 4, 0) << 7 | OP_STORE;
    }
    static uint32_t B(uint32_t imm, uint32_t rs2, uint32_t rs1, uint32_t f3) {
        return bits(imm, 12, 12) << 31 | bits(imm, 10, 5) << 25 | rs2 << 20 | rs1 << 15 | f3 << 12
            | bits(imm, 4, 1) << 8 | bits(imm, 11, 11) << 7 | OP_BRANCH;
    }
    static uint32_t J(uint32_t imm, uint32_t rd) {
        return bits(imm, 20, 20) << 31 | bits(imm, 10, 1) << 21 | bits(imm, 11, 11) << 20
            | bits(imm, 19, 12) << 12 | rd << 7 | OP_JAL;
    }
    static uint32_t CJ(uint32_t imm) {                                          // c.j
        return 5 << 13 | bits(imm, 11, 11) << 12 | bits(imm, 4, 4) << 11 | bits(imm, 9, 8) << 9
            | bits(imm, 10, 10) << 8 | bits(imm, 6, 6) << 7 | bits(imm, 7, 7) << 6
            | bits(imm, 3, 1) << 3 | bits(imm, 5, 5) << 2 | 1;
    }
    static uint32_t CB(uint32_t imm, uint32_t rs1, bool ne) {                   // c.beqz、c.bnez
        return (6u + ne) << 13 | bits(imm, 8, 8) << 12 | bits(imm, 4, 3) << 10 | (rs1 - 8) << 7
            | bits(imm, 7, 6) << 5 | bits(imm, 2, 1) << 3 | bits(imm, 5, 5) << 2 | 1;
    }

    void li(uint32_t rd, uint32_t v) {
        const uint32_t low = sext(v, 12);
        if (v == low) return put32(I(low, ZERO, 0, rd));
        put32(((v - low) & 0xfffff000) | rd << 7 | OP_LUI);
        if (low) put32(I(low, rd, 0, rd));
    }
    void la(uint32_t rd, uint32_t label) {                  // auipc + addi，地址最后再填
        fixes.push_back({Fix::LA, at, label});
        put32(rd << 7 | OP_AUIPC), put32(I(0, rd, 0, rd));
    }
    void patch_la(uint32_t where, uint32_t rd, uint32_t to) {
        const uint32_t d = to - where, low = sext(d, 12);
        patch(where, ((d - low) & 0xfffff000) | rd << 7 | OP_AUIPC);
        patch(where + 4, I(low, rd, 0, rd));
    }
    void csr(uint32_t f3, uint32_t num, uint32_t src, uint32_t rd) {
        put32(num << 20 | src << 15 | f3 << 12 | rd << 7 | OP_SYSTEM);
    }
    // 先前空出来的那条分支，跳到现在这里
    void land(uint32_t where, uint32_t f3, uint32_t a, uint32_t b) {
        patch(where, B(at - where, b, a, f3));
    }

    // ───────────────────────── 随机的操作数 ─────────────────────────
    static bool reserved(uint32_t r) { return r == SP || r == GP || r == TP || r == S0 || r == S1; }
    bool writable(uint32_t r) const {                       // 函数里也不能弄丢返回地址
        return !reserved(r) && !(in_function && (r == RA || r == T0));
    }
    // 集中使用几个寄存器，前后指令才容易撞上
    uint32_t hot[5] = {10, 11, 12, 15, 6};
    uint32_t hot_one() { return hot[rng.below(5)]; }
    uint32_t src() { return rng.chance(w_hot) ? hot_one() : rng.below(32); }
    uint32_t dst() {
        if (rng.chance(0.05)) return ZERO;
        if (rng.chance(w_hot)) return hot_one();
        for (;;) {
            const uint32_t r = rng.below(32);
            if (writable(r)) return r;
        }
    }
    uint32_t temp() { return 28 + rng.below(4); }           // 临时放一放地址
    uint32_t special() {
        static const uint32_t V[] = {0, 1, 2, 7, 0xff, 0x8000, 0xffff, 0x7fffffff, 0x80000000,
                                     ~6u, ~0u};
        return rng.chance(0.6) ? V[rng.below(11)] : rng.next() >> rng.below(32);
    }
    uint32_t pointer() { static const uint32_t P[] = {SP, S0, S1}; return P[rng.below(3)]; }
    uint32_t offset(uint32_t size) {                        // 多数落在指针附近的几行里，少数散开
        const int o = rng.chance(0.75) ? rng.range(-24, 40) : rng.range(-1000, 1000);
        return uint32_t(o) & ~(size - 1);
    }
    // labels 里已含当前段：至少是下一段
    uint32_t next_label(uint32_t far = 6) { return uint32_t(labels.size()) + rng.below(far); }

    // ───────────────────────── 不会惹麻烦的指令，随便放在哪里都行 ─────────────────────────
    uint32_t safe16() {                                     // 随机抓 16 位，看它展开以后是什么
        for (;;) {
            const uint32_t c = rng.next() & 0xffff, x = (c & 3) == 3 ? 0 : expand_rvc(c);
            const uint32_t op = x & 0x7f;
            if (x && (op == OP_IMM || op == OP_REG || op == OP_LUI) && writable(bits(x, 11, 7)))
                return c;
        }
    }
    uint32_t filler() {                                     // 同上，而且不碰 temp() 的那几个寄存器
        for (;;) {
            const uint32_t c = safe16();
            if (bits(expand_rvc(c), 11, 7) < 28) return c;
        }
    }
    void safe() {
        if (opt.c && rng.chance(0.5)) return put16(safe16());
        const uint32_t k = rng.below(10), f3 = rng.below(8);
        const uint32_t alt = (f3 == 0 || f3 == 5) && rng.chance(0.5) ? 0x20 : 0;         // sub、sra
        if (k < 5) return put32(R(alt, src(), src(), f3, dst()));
        if (k == 8) return put32((rng.next() & 0xfffff000) | dst() << 7 | OP_LUI);
        if (k == 9) return put32((rng.next() & 0xfffff000) | dst() << 7 | OP_AUIPC);
        if (f3 == 1) return put32(R(0, rng.below(32), src(), 1, dst(), OP_IMM));           // slli
        if (f3 == 5) return put32(R(alt, rng.below(32), src(), 5, dst(), OP_IMM));   // srli、srai
        put32(I(rng.next(), src(), f3, dst()));
    }

    // ───────────────────────── 访存 ─────────────────────────
    void memory() {
        const uint32_t p = pointer();
        const bool st = rng.chance(0.45);
        if (opt.c && rng.chance(0.35)) return memory16(p, st);
        static const uint32_t LOADS[] = {0, 1, 2, 2, 4, 5};
        const uint32_t f3 = st ? rng.below(3) : LOADS[rng.below(6)];
        uint32_t o = offset(1u << (f3 & 3));
        if (rng.chance(0.04)) o |= 1;                       // 没对齐：异常
        put32(st ? S(o, src(), p, f3) : I(o, p, f3, dst(), OP_LOAD));
    }
    void memory16(uint32_t p, bool st) {
        const uint32_t o = rng.below(12) * 4, r = st ? src() : dst(), rc = 2 + rng.below(6);
        if (p != SP)                                        // c.lw、c.sw，用 a0 – a5
            put16((st ? 6u : 2u) << 13 | bits(o, 5, 3) << 10 | (p - 8) << 7 | bits(o, 2, 2) << 6
                  | bits(o, 6, 6) << 5 | rc << 2);
        else if (st)                                        // c.swsp
            put16(6 << 13 | bits(o, 5, 2) << 9 | bits(o, 7, 6) << 7 | r << 2 | 2);
        else if (r)                                         // c.lwsp 不许写 x0
            put16(2 << 13 | bits(o, 5, 5) << 12 | r << 7 | bits(o, 4, 2) << 4 | bits(o, 7, 6) << 2
                  | 2);
        else
            safe();
    }
    void bad_memory() {                                     // 不存在的地址，存储区、设备区里都有
        const uint32_t t = temp();
        const bool cached = rng.chance(0.6);
        put32(((cached ? 0x90000000u : 0x40000000u) + (rng.below(16) << 12)) | t << 7 | OP_LUI);
        const bool st = rng.chance(0.5) && (opt.holes || !cached);
        const uint32_t o = uint32_t(4 * rng.range(-64, 64));
        put32(st ? S(o, src(), t, 2) : I(o, t, 2, dst(), OP_LOAD));
        // 出错的消息从存储器回来之前，后面的除法已经开始算了
        if (rng.chance(0.4)) muldiv();
    }
    // 地址最高位是 0 的：多数是测试台的设备，每次读到的都不一样，读几次就是几次；
    // 有时是窗口里的普通存储器
    void device() {
        const uint32_t t = temp();
        put32((rng.chance(0.7) ? DEV : base - 0x1000) | t << 7 | OP_LUI);
        for (int n = rng.range(1, 3); n > 0; n--) {
            const uint32_t f3 = rng.below(3), o = 0x100 + (rng.below(64) << f3);
            uint32_t d = dst();
            // 地址寄存器被读到的随机数盖掉，下一条 store 就不知道写到哪里去了
            if (!opt.holes && d == t) d = ZERO;
            if (rng.chance(0.4)) put32(S(o, src(), t, f3));
            else put32(I(o, t, f3 < 2 ? f3 | rng.below(2) << 2 : f3, d, OP_LOAD));
            if (opt.holes && rng.chance(0.4)) safe();       // 同样的理由：它可能改掉地址寄存器
        }
    }
    void atomic() {
        if (!opt.a) return memory();
        const uint32_t t = temp(), p = pointer(), o = offset(4), aqrl = rng.below(4);
        const auto point = [&](uint32_t more) { put32(I(o + more, p, 0, t)); };
        point(rng.chance(0.03) ? 2 : 0);
        if (rng.chance(0.03)) put32(DEV | t << 7 | OP_LUI);             // 对设备做原子操作：异常
        if (rng.chance(0.03)) put32(0x90000000 | t << 7 | OP_LUI);      // 不存在的存储器
        const auto amo = [&](uint32_t f5, uint32_t rs2) {
            put32(R(f5 << 2 | aqrl, rs2, t, 2, dst(), OP_AMO));
        };
        if (rng.chance(0.6)) {
            static const uint32_t F5[] = {0, 1, 4, 8, 12, 16, 20, 24, 28};
            return amo(F5[rng.below(9)], src());
        }
        amo(2, 0);                                          // lr
        if (rng.chance(0.3)) safe();
        if (rng.chance(0.15)) memory();
        if (rng.chance(0.1)) put32(0x00000073);             // ecall：预约作废
        // 中间的指令可能改了地址寄存器，重新算一遍。有时故意换一个地址：sc 该失败
        point(rng.chance(0.15) ? 4 : 0);
        amo(3, src());                                      // sc
        if (rng.chance(0.3)) point(0), amo(3, src());       // 再来一次：一定失败
    }

    // ───────────────────────── 会等的运算 ─────────────────────────
    void muldiv() {
        if (!opt.m) return safe();
        const uint32_t a = src(), b = src();
        if (rng.chance(0.4) && a && writable(a)) li(a, special());
        if (rng.chance(0.4) && b && writable(b)) li(b, special());
        if (rng.chance(0.1)) {                              // 唯一会溢出的除法：-2^31 ÷ -1
            li(30, 0x80000000), li(31, ~0u);
            return put32(R(1, 31, 30, 4 + rng.below(4), dst()));
        }
        for (int n = rng.range(1, 3); n > 0; n--)
            put32(R(1, b, rng.chance(0.7) ? a : src(), rng.below(8), dst()));
    }
    void custom() {                                         // 自定义指令：多数合法，偶尔不合法
        for (int n = rng.range(1, 4); n > 0; n--) {
            const uint32_t f = rng.chance(0.95) ? opt.custom[rng.below(uint32_t(opt.custom.size()))]
                                                : rng.next() & 0xfe007000;
            put32(f | src() << 20 | src() << 15 | dst() << 7 | OP_CUSTOM0);
        }
    }

    // ───────────────────────── 控制流 ─────────────────────────
    void branch() {
        static const uint32_t F3[] = {0, 1, 4, 5, 6, 7};
        const uint32_t f3 = F3[rng.below(6)], to = next_label();
        if (opt.c && rng.chance(0.35)) {
            fixes.push_back({Fix::C_BEQZ, at, to});
            return put16(CB(0, 8 + rng.below(8), rng.chance(0.5)));
        }
        fixes.push_back({Fix::BRANCH, at, to});
        put32(B(0, src(), src(), f3));
    }
    void jump() {
        const uint32_t to = next_label();
        if (opt.c && rng.chance(0.4)) {
            fixes.push_back({Fix::C_J, at, to});
            return put16(CJ(0));
        }
        if (rng.chance(0.6)) {
            fixes.push_back({Fix::JAL, at, to});
            return put32(J(0, in_function ? uint32_t(ZERO) : dst()));
        }
        const uint32_t t = temp();                          // jalr，有时故意让目标的最低位是 1
        la(t, to);
        const uint32_t rd = in_function || rng.chance(0.5) ? uint32_t(ZERO) : dst();
        put32(I(rng.chance(0.3), t, 0, rd, OP_JALR));
    }
    uint32_t any_function() { return functions[rng.below(uint32_t(functions.size()))]; }
    void call() {
        if (functions.empty() || in_function) return jump();
        const uint32_t d = any_function() - at, low = sext(d, 12);
        if (rng.chance(0.7)) return put32(J(d, RA));
        put32(((d - low) & 0xfffff000) | T1 << 7 | OP_AUIPC);
        put32(I(low, T1, 0, RA, OP_JALR));
    }
    // 通过寄存器轮流调用两个函数：同一条 jalr，目标每次不同
    void indirect() {
        if (functions.size() < 2 || in_function || in_loop) return jump();
        li(GP, uint32_t(rng.range(2, 6)));
        const uint32_t top = at;
        put32(S(0x3c, GP, TP, 2));                          // 函数里可能也有循环，会用掉 gp
        put32(I(1, GP, 7, 28));
        li(T1, any_function());
        const uint32_t skip_other = hole();
        li(T1, any_function());
        land(skip_other, 0, 28, ZERO);
        put32(I(0, T1, 0, RA, OP_JALR));
        put32(I(0x3c, TP, 2, GP, OP_LOAD));
        again(top);
    }
    void again(uint32_t top) {                              // 循环的结尾：gp 减 1，不是 0 就回去
        put32(I(~0u, GP, 0, GP));
        put32(B(top - at, ZERO, GP, 1));
    }
    void loop() {
        if (in_loop) return safe();
        in_loop = true;
        li(GP, uint32_t(rng.range(2, 9)));
        if (opt.c && rng.chance(0.3) && !(at & 2)) put16(1);            // 循环体有时从字的中间开始
        const uint32_t top = at;
        // 循环体里不设标号：从外面跳进来，圈数就乱了
        for (int n = rng.range(1, 6); n > 0; n--) {
            const uint32_t k = rng.below(10);
            if (k < 4) safe();
            else if (k < 7) memory();
            else if (k < 8) muldiv();
            else if (k < 9) atomic();
            else skip();
        }
        again(top);
        in_loop = false;
    }
    void skip() {                                           // 小分支：成不成立看循环到了第几圈
        const uint32_t t = temp();
        put32(I(uint32_t(rng.range(1, 3)), GP, 7, t));
        const uint32_t where = hole();
        for (int n = rng.range(1, 3); n > 0; n--) safe();
        land(where, rng.below(2), t, ZERO);
    }
    // 从一条 32 位指令的中间进去：合法，而且同一段字节换个起点就是另一串指令
    void middle() {
        if (!opt.c || in_loop) return safe();
        in_loop = true;
        li(GP, uint32_t(rng.range(2, 6)));
        put32(I(0, A7, 0, T1));                             // t1 = a7：下面那条 beq 一定成立
        const uint32_t top = at, t = temp();
        put32(I(1, GP, 7, t));
        const uint32_t to_middle = hole();                  // 单数圈：直接跳进后半
        const uint32_t whole = at;
        const uint32_t k = rng.below(8), low = (rng.next() & 0xf000) | t << 7 | OP_LUI;
        const uint32_t half = CJ(4 * uint32_t(rng.range(1, 7)));
        // 前一半的机会：整条是分支，它的后半又恰好是一条 addi t1, … 的前半。
        // 其余多数让后半是一条 c.j：从中间进来会跳走，BTB 就在这个半字上记一笔；从头执行时，
        // 它只是别的指令的一部分：要么是 lui（高 16 位随便放），要么是以 sp 为基址的 lb、sb
        if (k < 4) put32(B(32 + 2 * rng.below(16), A7, T1, 0)), put16(safe16());
        else if (k == 4) put32(safe16() << 16 | low);
        else if (k == 5) put32(half << 16 | low);
        else if (k == 6) put32(half << 16 | t << 7 | OP_LOAD);
        else put32(half << 16 | rng.below(32) << 7 | OP_STORE);
        // 分支落在后面这一片里。全用 16 位的，每个半字就都是一条指令的开头
        while (at < whole + 72) put16(safe16());
        patch(to_middle, B(whole + 2 - to_middle, ZERO, t, 1));
        put32(I(0, A7, 0, T1));
        again(top);
        in_loop = false;
    }
    // 跳到取不到指令的地方。handler 从 12(tp) 取“回来的地址”
    void bad_jump() {
        const uint32_t t = 28 + rng.below(3), end = base + SIZE, k = rng.below(4);
        la(31, uint32_t(labels.size()));
        put32(S(12, 31, TP, 2));
        uint32_t where = k == 0 ? 0x90000000 + 4 * rng.below(64)
                       : k == 1 ? 0x40000000 + 4 * rng.below(64)
                       : k == 2 ? end - 8 + 2 * rng.below(opt.c ? 4 : 1)        // RAM 的最末尾
                                : end;
        if (!opt.c && rng.chance(0.3)) where |= 2;          // 没有 C 时：目标没对齐，异常 0
        li(t, where);
        const uint32_t rd = rng.chance(0.5) ? uint32_t(ZERO) : dst();
        put32(I(0, t, 0, rd == 31 ? uint32_t(ZERO) : rd, OP_JALR));
    }

    // ───────────────────────── 系统 ─────────────────────────
    void system() {
        static const uint32_t READ[] = {
            CSR_MSTATUS, CSR_MISA, CSR_MIE, CSR_MIP, CSR_MTVEC, CSR_MSCRATCH, CSR_MEPC, CSR_MCAUSE,
            CSR_MTVAL, CSR_MCYCLE, CSR_MCYCLEH, CSR_MINSTRET, CSR_MINSTRETH, CSR_CYCLE, CSR_CYCLEH,
            CSR_TIME, CSR_TIMEH, CSR_INSTRET, CSR_INSTRETH, CSR_MHARTID, CSR_MCOUNTEREN,
            CSR_MCONFIGPTR, 0xb03, 0x323};
        const uint32_t k = rng.below(20), t = temp();
        if (k < 6) {                                        // 连着读几个
            for (int i = rng.range(2, 8); i > 0; i--) csr(2, READ[rng.below(24)], ZERO, dst());
            return;
        }
        if (k < 8) return csr(1 + rng.below(3), CSR_MSCRATCH, src(), dst());
        if (k < 9) return csr(5 + rng.below(3), CSR_MSCRATCH, rng.below(32), dst());
        if (k < 10) return csr(6 + rng.below(2), CSR_MSTATUS, 8, dst());        // 开关中断
        if (k < 11) return rng.chance(0.4) ? counter_carry() : write_csr();
        if (k < 12) {                                       // mie：至少开着一种，wfi 才等得到
            static const uint32_t E[] = {0x888, 0x880, 0x808, 0x088, 0x800, 0x080, 0x008};
            li(t, E[rng.below(7)]);
            return csr(1, CSR_MIE, t, dst());
        }
        if (k < 13) {                                       // mstatus 整个写：MPP、MPRV、TW 都随机
            li(t, rng.next() & 0x00223888);
            return csr(1, CSR_MSTATUS, t, dst());
        }
        if (k < 14) {
            // 直接模式、向量模式。直接模式有时跳过向量表，handler 的第一条就是 store：
            // 刚刚出过错的 D-cache 马上又有活干
            const uint32_t h = base + HANDLER;
            li(t, rng.chance(0.4) ? h + 64 : h | rng.below(4));
            return csr(1, CSR_MTVEC, t, ZERO);
        }
        if (k < 15) {
            // mret 到下一段，特权级随机。先关中断：写好 mepc 之后再来一次中断，它就被冲掉了
            csr(7, CSR_MSTATUS, 8, ZERO);
            la(t, uint32_t(labels.size()));
            csr(1, CSR_MEPC, t, ZERO);
            li(t, rng.next() & 0x1880);
            csr(1, CSR_MSTATUS, t, ZERO);
            return put32(0x30200073);
        }
        if (k < 17) return put32(0x00000073);               // ecall：handler 会顺便换一次特权级
        if (k < 18) return opt.c && rng.chance(0.5) ? put16(0x9002) : put32(0x00100073);   // ebreak
        if (k < 19 && opt.irq) {
            li(t, 0x888), csr(2, CSR_MIE, t, ZERO);
            return put32(0x10500073);                       // wfi
        }
        illegal();
    }
    void write_csr() {
        static const uint32_t W[] = {CSR_MCAUSE, CSR_MTVAL, CSR_MEPC, CSR_MCOUNTEREN, CSR_MIP,
                                     CSR_MCYCLE, CSR_MCYCLEH, CSR_MINSTRET, CSR_MINSTRETH};
        csr(1 + rng.below(3), W[rng.below(9)], src(), dst());
    }
    void counter_carry() {                                  // 低半马上要满，过几条指令读出两半
        const uint32_t low = rng.chance(0.5) ? CSR_MCYCLE : CSR_MINSTRET, t = temp();
        li(t, 0u - uint32_t(rng.range(1, 6)));
        csr(1, low, t, dst());
        for (int i = rng.range(0, 8); i > 0; i--) safe();
        csr(2, low | 0x80, ZERO, dst());
        csr(2, low, ZERO, dst());
    }
    void illegal() {
        for (;;) {
            if (opt.c && rng.chance(0.4)) {
                const uint32_t c = rng.next() & 0xffff;
                if ((c & 3) == 3 || expand_rvc(c)) continue;
                return put16(c);
            }
            uint32_t v = rng.next() | 3;
            if (rng.chance(0.5)) {                          // 差一点就合法的
                static const uint32_t O[] = {OP_REG, OP_IMM, OP_LOAD, OP_STORE, OP_BRANCH, OP_AMO,
                                             OP_SYSTEM, OP_JALR, OP_CUSTOM0, OP_CUSTOM1};
                v = (v & ~0x7fu) | O[rng.below(10)];
            }
            const uint32_t op = v & 0x7f, f3 = bits(v, 14, 12);
            if (op == OP_SYSTEM && f3 != 0 && f3 != 4)      // 写只读的 CSR
                v = 0xcu << 28 | (v & 0x000fffff) | 1u << 15;
            else if ((op == OP_CUSTOM0 && !opt.custom.empty()) || insn_name(v))
                continue;                                   // 真的合法，不要
            return put32(v);
        }
    }
    void fence() { put32(rng.chance(0.7) ? 0x0ff0000f : 0x0000100f); }

    // 自修改代码：改写后面的一个槽，fence.i，再执行它。循环两三圈，槽里每次都不一样
    void self_modify() {
        if (in_loop) return safe();
        in_loop = true;
        li(GP, uint32_t(rng.range(2, 4)));
        const uint32_t t = 28, v = 29, w = 30, top = at;
        hole(), hole();                                     // t = 槽的地址，最后再填
        // 两种内容轮换。一种是一条 32 位指令。sub、srai 合不合法要看后半条：预测器的旧记录会让
        // 取指把别处的半条拼到它后面，那时它“看起来”是非法的
        const uint32_t kind = rng.below(4), k = uint32_t(rng.range(-100, 100));
        const uint32_t one = kind == 0 ? R(0x20, 12, 10, 0, 11)
                           : kind == 1 ? R(0x20, rng.below(32), 10, 5, 11, OP_IMM)
                                       : I(k, 10, 0, 11);
        // 另一种是两条 16 位的，有时以 c.j 开头：同一个地址上先是跳转，后来变成 32 位指令的前半。
        // c.j 跳过后面几条。跳得远一点，照着旧记录取来的“后半条”才真的来自别处
        const uint32_t pad = opt.c ? 2 * rng.below(5) : 0;
        const uint32_t two = !opt.c ? I(5, 12, 4, 12)
                           : rng.chance(0.6) ? 1u << 16 | CJ(4 + 2 * pad)
                                             : safe16() << 16 | safe16();
        put32(I(1, GP, 7, w));
        const uint32_t to_two = hole();
        li(v, one);
        const uint32_t to_store = hole();
        land(to_two, 1, w, ZERO);
        li(v, two);
        patch(to_store, J(at - to_store, ZERO));
        const uint32_t store = at;                          // 槽的地址定了，才知道用 sw 还是两条 sh
        for (int i = 0; i < 3; i++) put32(I(0, 0, 0, 0));
        put32(0x0000100f);
        if (opt.c && rng.chance(0.5)) put16(1);
        const uint32_t slot = at;
        put32(one);
        for (uint32_t i = 0; i < pad; i++) put16(safe16());
        if (slot & 2) {
            patch(store, S(0, v, t, 1));
            patch(store + 4, R(0, 16, v, 5, v, OP_IMM));
            patch(store + 8, S(2, v, t, 1));
        } else {
            patch(store, S(0, v, t, 2));
            if (rng.chance(0.5)) patch(store + 4, S(offset(4), src(), pointer(), 2));
        }
        patch_la(top, t, slot);
        again(top);
        in_loop = false;
    }

    // ───────────────────────── 定向的一组：每种 32 位指令各来一遍 ─────────────────────────
    // 都从字的后半开始，后一半在下一个字里。在 uncached 区，这样的指令要分两次去取，
    // 而第二次只有确定要执行它时才许发出去
    uint32_t across(uint32_t insn, bool jumps = false) {    // 返回这条指令的地址
        if (opt.c && !(at & 2)) put16(filler());
        const uint32_t where = at;
        put32(insn);
        // 会跳的都跳到 where + 8，中间垫满 4 个字节；不跳的，后面有时接一条 16 位的
        if (opt.c) for (uint32_t i = jumps ? 2 : rng.below(2); i > 0; i--) put16(filler());
        else if (jumps) put32(I(0, 0, 0, 0));
        return where;
    }
    void every_kind() {
        for (uint32_t f3 = 0; f3 < 8; f3++) {
            const bool shift = f3 == 1 || f3 == 5;
            across(R(0, src(), src(), f3, dst()));
            if (f3 == 0 || f3 == 5) across(R(0x20, src(), src(), f3, dst()));
            if (f3 == 5) across(R(0x20, rng.below(32), src(), 5, dst(), OP_IMM));
            across(I(shift ? rng.below(32) : rng.next(), src(), f3, dst()));
            if (opt.m) across(R(1, src(), src(), f3, dst()));
            if (f3 < 6 && f3 != 3) across(I(offset(4), pointer(), f3, dst(), OP_LOAD));
            if (f3 < 3) across(S(offset(4), src(), pointer(), f3));
            if (f3 & 3) across(R(CSR_MSCRATCH >> 5, 0, src(), f3, dst(), OP_SYSTEM));
            if (f3 == 2 || f3 == 3) continue;
            const uint32_t a = src();                       // 分支：一次两边相同，一次随机
            across(B(8, a, a, f3), true), across(B(8, src(), src(), f3), true);
        }
        across((rng.next() & 0xfffff000) | dst() << 7 | OP_LUI);
        across((rng.next() & 0xfffff000) | dst() << 7 | OP_AUIPC);
        across(J(8, ZERO), true), across(J(8, RA), true);
        uint32_t ref = at;                                  // jalr
        hole(), hole();
        patch_la(ref, 28, across(I(0, 28, 0, RA, OP_JALR), true) + 8);
        for (uint32_t f5 = 0; opt.a && f5 < 32; f5 += f5 < 4 ? 1 : 4) {
            if (f5 != 3) put32(I(offset(4), pointer(), 0, 28));         // sc 接着用 lr 的地址
            across(R(f5 << 2, f5 == 2 ? uint32_t(ZERO) : src(), 28, 2, hot_one(), OP_AMO));
        }
        across(0x0ff0000f), across(0x0000100f);             // fence、fence.i
        across(0x00000073), across(0x00000073);             // ecall 两次：特权级换过去，再换回来
        across(0x00100073);                                 // ebreak
        across(0xffffffff), across(R(0x7f, 1, 2, 0, 3));    // 非法的
        csr(7, CSR_MSTATUS, 8, ZERO);                       // mret 到它自己的下一条，仍在 M 态
        ref = at;
        hole(), hole();
        csr(1, CSR_MEPC, 28, ZERO);
        li(29, 0x1880), csr(2, CSR_MSTATUS, 29, ZERO);
        patch_la(ref, 28, across(0x30200073) + 4);
        if (opt.irq) li(28, 0x888), csr(2, CSR_MIE, 28, ZERO), across(0x10500073);         // wfi
    }

    // ───────────────────────── 拼成一个程序 ─────────────────────────
    void item() {
        const double w[] = {
            8, 5 * w_mem, 0.3 * w_mem, 0.4 * w_mem, 1.5 * w_md, w_amo, 3 * w_cf, 1.2 * w_cf,
            0.9 * w_cf, 0.8 * w_cf, 0.3 * w_cf, 0.12 * w_sys, 1.2 * w_sys, 0.3 * w_sys,
            0.25 * w_sys, 0.15 * w_sys, opt.custom.empty() ? 0 : 1.5, 0.3 * w_cf};
        double sum = 0;
        for (const double v : w) sum += v;
        double pick = rng.next() / 4294967296.0 * sum;
        int k = 0;
        while (pick >= w[k] && k < 17) pick -= w[k++];
        // 函数里不换特权级、不跳飞、不改自己：保证能返回
        if (in_function && (k == 8 || k == 11 || k == 12 || k == 14 || k == 17)) k = 0;
        switch (k) {
        case 0: safe(); break;
        case 1: memory(); break;
        case 2: bad_memory(); break;
        case 3: device(); break;
        case 4: muldiv(); break;
        case 5: atomic(); break;
        case 6: branch(); break;
        case 7: jump(); break;
        case 8: call(); break;
        case 9: loop(); break;
        case 10: middle(); break;
        case 11: bad_jump(); break;
        case 12: system(); break;
        case 13: illegal(); break;
        case 14: self_modify(); break;
        case 15: fence(); break;
        case 16: custom(); break;
        default: indirect(); break;
        }
    }

    void sequence(int n) {                                  // 一串小段
        labels.clear(), fixes.clear();
        for (int i = 0; i < n; i++) labels.push_back(at), item();
        // 结尾留几条 nop，跳过头的分支落在那里
        for (int i = 0; i < 8; i++) labels.push_back(at), put32(I(0, 0, 0, 0));
        for (const Fix& f : fixes) {
            const uint32_t to = labels[std::min<size_t>(f.label, labels.size() - 1)];
            const uint32_t d = to - f.where, old = word(f.where), rd = bits(old, 11, 7);
            switch (f.kind) {
            case Fix::BRANCH:
                patch(f.where, B(d, bits(old, 24, 20), bits(old, 19, 15), bits(old, 14, 12)));
                break;
            case Fix::JAL: patch(f.where, J(d, rd)); break;
            case Fix::LA: patch_la(f.where, rd, to); break;
            // 16 位的够不着，就换成 c.nop
            case Fix::C_J: patch16(f.where, d < 2000 ? CJ(d) : 1); break;
            case Fix::C_BEQZ:
                patch16(f.where, d < 250 ? CB(d, 8 + bits(old, 9, 7), bits(old, 13, 13)) : 1);
                break;
            }
        }
    }

    void build_handler() {
        at = base + HANDLER;
        const uint32_t common = at + 64;
        // 向量表：每一项都去同一个地方。有的程序里，中断的那几项第一条就把请求撤掉，再落进下一项
        const bool at_once = rng.chance(0.5);
        for (uint32_t i = 0; i < 16; i++) {
            const bool irq = i == IRQ_SOFT || i == IRQ_TIMER || i == IRQ_EXT;
            put32(at_once && irq ? S(QUIET + 4 * i, ZERO, ZERO, 2) : J(common - at, ZERO));
        }
        put32(S(0, T0, TP, 2)), put32(S(4, T1, TP, 2)), put32(S(8, T2, TP, 2));
        // 把 trap 留下的现场都读一遍：不读出来，写错了也没有人知道
        csr(2, CSR_MTVAL, ZERO, T1), csr(2, CSR_MSTATUS, ZERO, T1), csr(2, CSR_MEPC, ZERO, T1);
        csr(2, CSR_MIP, ZERO, T1);
        csr(2, CSR_MCAUSE, ZERO, T0);
        const uint32_t to_irq = hole();                     // mcause 是负数：中断
        put32(I(2, T0, 3, T1));                             // 0、1：取指的异常，没有指令可以跳过去
        const uint32_t to_back = hole();

        // 别的异常：跳过出错的那一条。先看它有多长
        csr(2, CSR_MEPC, ZERO, T1);
        put32(I(0, T1, 5, T2, OP_LOAD));
        put32(I(3, T2, 7, T2)), put32(I(0u - 3, T2, 0, T2));
        put32(I(2, T1, 0, T1));
        const uint32_t to_short = hole();
        put32(I(2, T1, 0, T1));
        land(to_short, 1, T2, ZERO);
        csr(1, CSR_MEPC, T1, ZERO);
        // ecall 顺便换特权级：U 态来的回 M 态，M 态来的回 U 态。0x1800 是 mstatus.MPP
        li(T2, 0x1800);
        put32(I(EXC_ECALL_U, ZERO, 0, T1));
        const uint32_t not_u = hole();
        csr(2, CSR_MSTATUS, T2, ZERO);
        land(not_u, 1, T0, T1);
        put32(I(EXC_ECALL_M, ZERO, 0, T1));
        const uint32_t not_m = hole();
        csr(3, CSR_MSTATUS, T2, ZERO);
        land(not_m, 1, T0, T1);
        const uint32_t out1 = hole();

        land(to_back, 1, T1, ZERO);                         // 取指的异常：回到事先存好的地方
        put32(I(12, TP, 2, T1, OP_LOAD)), csr(1, CSR_MEPC, T1, ZERO);
        const uint32_t out2 = hole();

        land(to_irq, 4, T0, ZERO);                          // 中断：撤掉请求，写 1 << 编号
        put32(I(31, T0, 7, T0)), put32(I(1, ZERO, 0, T1)), put32(R(0, T0, T1, 1, T1));
        put32(DEV | T2 << 7 | OP_LUI), put32(S(0, T1, T2, 2));
        for (int i = rng.range(0, 3); i > 0; i--) put32(I(4 * rng.below(8), TP, 2, T1, OP_LOAD));

        patch(out1, J(at - out1, ZERO)), patch(out2, J(at - out2, ZERO));
        put32(I(0, TP, 2, T0, OP_LOAD));
        put32(I(4, TP, 2, T1, OP_LOAD));
        put32(I(8, TP, 2, T2, OP_LOAD));
        put32(0x30200073);
    }

    void build_functions() {
        uint32_t near = base + FUNCS, far = base - WINDOW_FUNCS;        // 一半放在窗口里
        in_function = true;
        for (uint32_t f = uint32_t(rng.range(3, 9)); f > 0; f--) {
            uint32_t& place = rng.chance(0.5) ? near : far;
            at = place;
            if (opt.c && rng.chance(0.5)) put16(1);
            const uint32_t entry = at;
            sequence(rng.range(1, 8));
            // 有的函数再调用一个已经生成好的：返回地址先存到自己的一格里
            if (!functions.empty() && rng.chance(0.6)) {
                put32(S(0x40 + 4 * f, RA, TP, 2));
                put32(J(any_function() - at, RA));
                put32(I(0x40 + 4 * f, TP, 2, RA, OP_LOAD));
            }
            if (opt.c && rng.chance(0.6)) put16(0x8082); else put32(I(0, RA, 0, ZERO, OP_JALR));
            functions.push_back(entry);
            place = (at + 3) & ~3u;
        }
        in_function = false;
    }

    void build() {
        for (uint32_t i = 0; i < 0x8000; i++) byte(base + DATA + i) = uint8_t(rng.next());
        for (uint32_t i = 0; i < 0x1000; i++) byte(base - 0x1000 + i) = uint8_t(rng.next());
        // 这个程序偏重什么，也是随机的
        const double scale[] = {0.3, 1, 1, 3};
        w_mem = scale[rng.below(4)], w_cf = scale[rng.below(4)], w_sys = scale[rng.below(4)] * 0.6;
        w_md = scale[rng.below(4)], w_amo = scale[rng.below(4)], w_hot = 0.3 + 0.15 * rng.below(4);
        for (uint32_t& h : hot) if (rng.chance(0.3)) h = 10 + rng.below(6);

        build_handler();
        // RAM 的最后几个字节：能执行，执行完就掉出 RAM。最后一个半字有时是半条 32 位指令
        at = base + SIZE - 8;
        if (opt.c) {
            put16(safe16()), put16(1), put16(1), put16(rng.chance(0.5) ? 0x0013 : 0x0001);
        } else {
            put32(I(1, 10, 0, 10)), put32(I(1, 11, 0, 11));
        }
        build_functions();

        // 主程序：handler、指针、寄存器初值
        const bool in_window = rng.chance(opt.every_kind ? 0.7 : 0.25);
        const uint32_t start = in_window ? base - WINDOW : base + CODE;
        at = base;
        put32(J(start - base, ZERO));
        at = start;
        li(TP, base + SAVE);
        li(T0, base + HANDLER + rng.below(2));
        csr(1, CSR_MTVEC, T0, ZERO);
        li(T0, 0x888);
        csr(1, CSR_MIE, T0, ZERO);
        if (opt.u) csr(1, CSR_MCOUNTEREN, rng.below(2) ? T0 : ZERO, ZERO);
        li(GP, rng.next());
        const uint32_t p = base + DATA + 0x1000 + 4 * rng.below(16);
        li(SP, p);
        li(S0, p + 0x1000 * uint32_t(rng.range(1, 2)));
        li(S1, p + 0x800 * uint32_t(rng.range(1, 6)));
        // 没写过的寄存器上电时是随机数，两边不会一样：全都写一遍
        for (uint32_t r = 1; r < 32; r++)
            if (!reserved(r)) li(r, rng.chance(0.4) ? special() : rng.next());
        if (rng.chance(0.7)) csr(6, CSR_MSTATUS, 8, ZERO);
        if (opt.every_kind) every_kind(), every_kind();
        else sequence(opt.length);
        // 结尾：先让脏行都写回去，测试台好把整片 RAM 和 ISS 的比一遍；再写关机口，报告通过
        put32(0x0000100f);
        li(T0, 0x00100000), li(T1, 0x5555);
        put32(S(0, T1, T0, 2));
        put32(J(0, ZERO));
        if (at - start > WINDOW - WINDOW_FUNCS || at - start > FUNCS - CODE)
            std::fprintf(stderr, "randprog：程序太长，盖住了函数区\n"), std::abort();
    }
};
