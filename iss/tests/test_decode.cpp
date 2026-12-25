// test_decode.cpp —— 执行部分（hart.cpp 的 switch）和反汇编表（disasm.cpp 的表）是分开写的，
// 这里让它们互相核对：一个编码，表里有，执行时就不能是非法指令；表里没有，执行时就必须是。
//   test_decode              全部 65536 个 16 位编码，加上几千万个随机的 32 位编码
//   test_decode --table      打印每个 16 位编码展开成什么、每个 CSR 叫什么、十万个随机的 32 位编码反汇编成什么
//                            （tests/check.py 拿去和 Python 的结果比较）
#include <cstdio>
#include <cstring>
#include <random>

#include "rv32.h"

namespace {
std::mt19937 rng(2026);

// 第 i 个随机的 32 位编码：完全随机的几乎都不合法，所以一半用真实的 opcode，其中又有一半把 funct7 清成 0 或 0x20
uint32_t random_insn(int i) {
    static const uint32_t OPCODES[] = {OP_LOAD, OP_MISC_MEM, OP_IMM, OP_AUIPC, OP_STORE, OP_AMO,
                                       OP_REG, OP_LUI, OP_BRANCH, OP_JALR, OP_JAL, OP_SYSTEM};
    uint32_t insn = rng();
    if (i % 2) insn = (insn & ~0x7fu) | OPCODES[rng() % 12];
    if (i % 4 == 3) insn &= ~(rng() % 2 ? 0xbe000000u : 0xfe000000u);
    // ecall 一族附近的编码
    if (i % 16 == 5) insn = (insn & 0x0ff00000) | 0x73;
    return insn | 3;
}
}  // namespace

int main(int argc, char** argv) {
    if (argc > 1 && std::strcmp(argv[1], "--table") == 0) {
        for (uint32_t c = 0; c < 65536; c++)
            if ((c & 3) != 3) std::printf("%04x %08x %s\n", c, expand_rvc(c),
                                          disasm(c, 0x1000).c_str());
        for (uint32_t num = 0; num < 4096; num++)
            if (csr_name(num)) std::printf("csr %x %s\n", num, csr_name(num));
        for (int i = 0; i < 100000; i++) {
            const uint32_t insn = random_insn(i);
            std::printf("insn %08x %s\n", insn, disasm(insn, 0x1000).c_str());
        }
        return 0;
    }
    Config cfg = Config::platform();
    cfg.ram_size = 4096;
    Bus bus(cfg);
    uint64_t checked = 0, legal = 0, wrong = 0;
    const auto test = [&](uint32_t insn) {
        std::memcpy(bus.at(cfg.ram_base), &insn, 4);
        Hart hart(cfg, bus);
        const Retire& r = hart.step();
        const bool illegal = r.trap && r.cause == EXC_ILLEGAL, known = insn_name(insn) != nullptr;
        // 编号不存在的 CSR 也是非法指令
        const bool csr = (insn & 0x7f) == OP_SYSTEM && bits(insn, 14, 12) != 0;
        checked++;
        legal += !illegal;
        if (csr ? illegal || known : illegal != known) return;
        if (wrong++ < 10) std::printf("FAIL  %08x：反汇编是 %s，执行时%s\n", insn, disasm(insn, 0).c_str(),
                                      illegal ? "非法" : "合法");
    };
    for (uint32_t c = 0; c < 65536; c++)
        if ((c & 3) != 3) test(c);
    for (int i = 0; i < 20000000; i++) test(random_insn(i));
    std::printf("%s  译码核对：%llu 个编码，其中合法的 %llu 个，两张表说法不同的 %llu 个\n", wrong ? "FAIL" : "PASS",
                (unsigned long long)checked, (unsigned long long)legal, (unsigned long long)wrong);
    return wrong != 0;
}
