// disasm.cpp —— 反汇编：一张表，每条指令一项。执行部分（hart.cpp）不用这张表，两边可以互相核对。
#include "rv32.h"

#include <cstdarg>
#include <cstdio>

const char* const REG_NAME[32] = {
    "zero", "ra", "sp", "gp", "tp", "t0", "t1", "t2", "s0", "s1", "a0", "a1", "a2", "a3", "a4",
    "a5", "a6", "a7", "s2", "s3", "s4", "s5", "s6", "s7", "s8", "s9", "s10", "s11", "t3", "t4",
    "t5", "t6"};

namespace {
// 机器码与 mask 相与，等于 match，就是这条指令。format 里的字母换成操作数，其余字符照抄：
//   d s t  寄存器 rd rs1 rs2       i S  I 型、S 型立即数    u  lui / auipc 的高 20 位    h  移位量
//   b j    分支、jal 的目标地址    c    CSR 的名字          z  5 位无符号立即数          p  fence 的两个集合
struct Row { const char* name; uint32_t mask, match; const char* format; };
const uint32_t U = 0x7f, I = 0x707f, R = 0xfe00707f, A = 0xf800707f, ALL = ~0u;
const Row TABLE[] = {
    {"lui", U, 0x37, "d, u"},              {"auipc", U, 0x17, "d, u"},
    {"jal", U, 0x6f, "d, j"},              {"jalr", I, 0x67, "d, i(s)"},
    {"beq", I, 0x0063, "s, t, b"},         {"bne", I, 0x1063, "s, t, b"},
    {"blt", I, 0x4063, "s, t, b"},         {"bge", I, 0x5063, "s, t, b"},
    {"bltu", I, 0x6063, "s, t, b"},        {"bgeu", I, 0x7063, "s, t, b"},
    {"lb", I, 0x0003, "d, i(s)"},          {"lh", I, 0x1003, "d, i(s)"},
    {"lw", I, 0x2003, "d, i(s)"},          {"lbu", I, 0x4003, "d, i(s)"},
    {"lhu", I, 0x5003, "d, i(s)"},         {"sb", I, 0x0023, "t, S(s)"},
    {"sh", I, 0x1023, "t, S(s)"},          {"sw", I, 0x2023, "t, S(s)"},
    {"addi", I, 0x0013, "d, s, i"},        {"slti", I, 0x2013, "d, s, i"},
    {"sltiu", I, 0x3013, "d, s, i"},       {"xori", I, 0x4013, "d, s, i"},
    {"ori", I, 0x6013, "d, s, i"},         {"andi", I, 0x7013, "d, s, i"},
    {"slli", R, 0x00001013, "d, s, h"},    {"srli", R, 0x00005013, "d, s, h"},
    {"srai", R, 0x40005013, "d, s, h"},    {"add", R, 0x00000033, "d, s, t"},
    {"sub", R, 0x40000033, "d, s, t"},     {"sll", R, 0x00001033, "d, s, t"},
    {"slt", R, 0x00002033, "d, s, t"},     {"sltu", R, 0x00003033, "d, s, t"},
    {"xor", R, 0x00004033, "d, s, t"},     {"srl", R, 0x00005033, "d, s, t"},
    {"sra", R, 0x40005033, "d, s, t"},     {"or", R, 0x00006033, "d, s, t"},
    {"and", R, 0x00007033, "d, s, t"},     {"mul", R, 0x02000033, "d, s, t"},
    {"mulh", R, 0x02001033, "d, s, t"},    {"mulhsu", R, 0x02002033, "d, s, t"},
    {"mulhu", R, 0x02003033, "d, s, t"},   {"div", R, 0x02004033, "d, s, t"},
    {"divu", R, 0x02005033, "d, s, t"},    {"rem", R, 0x02006033, "d, s, t"},
    {"remu", R, 0x02007033, "d, s, t"},    {"lr.w", 0xf9f0707f, 0x1000202f, "d, (s)"},
    {"sc.w", A, 0x1800202f, "d, t, (s)"},  {"amoswap.w", A, 0x0800202f, "d, t, (s)"},
    {"amoadd.w", A, 0x202f, "d, t, (s)"},  {"amoxor.w", A, 0x2000202f, "d, t, (s)"},
    {"amoand.w", A, 0x6000202f, "d, t, (s)"},   {"amoor.w", A, 0x4000202f, "d, t, (s)"},
    {"amomin.w", A, 0x8000202f, "d, t, (s)"},   {"amomax.w", A, 0xa000202f, "d, t, (s)"},
    {"amominu.w", A, 0xc000202f, "d, t, (s)"},  {"amomaxu.w", A, 0xe000202f, "d, t, (s)"},
    {"pause", ALL, 0x0100000f, ""},        {"fence.tso", ALL, 0x8330000f, ""},
    {"fence", I, 0x000f, "p"},             {"fence.i", I, 0x100f, ""},
    {"ecall", ALL, 0x00000073, ""},        {"ebreak", ALL, 0x00100073, ""},
    {"mret", ALL, 0x30200073, ""},         {"wfi", ALL, 0x10500073, ""},
    {"csrrw", I, 0x1073, "d, c, s"},       {"csrrs", I, 0x2073, "d, c, s"},
    {"csrrc", I, 0x3073, "d, c, s"},       {"csrrwi", I, 0x5073, "d, c, z"},
    {"csrrsi", I, 0x6073, "d, c, z"},      {"csrrci", I, 0x7073, "d, c, z"},
};

const struct { uint32_t num; const char* name; } CSRS[] = {
    {0x300, "mstatus"}, {0x301, "misa"}, {0x304, "mie"}, {0x305, "mtvec"}, {0x306, "mcounteren"},
    {0x30a, "menvcfg"}, {0x310, "mstatush"}, {0x340, "mscratch"}, {0x341, "mepc"},
    {0x342, "mcause"}, {0x343, "mtval"}, {0x344, "mip"},
    {0xb00, "mcycle"}, {0xb02, "minstret"}, {0xb80, "mcycleh"},
    {0xb82, "minstreth"}, {0xc00, "cycle"}, {0xc01, "time"}, {0xc02, "instret"}, {0xc80, "cycleh"},
    {0xc81, "timeh"}, {0xc82, "instreth"}, {0xf11, "mvendorid"}, {0xf12, "marchid"},
    {0xf13, "mimpid"}, {0xf14, "mhartid"}, {0xf15, "mconfigptr"},
    // 下面这些没有实现，访问会引发非法指令异常；列出来只为了显示名字
    {0x100, "sstatus"}, {0x104, "sie"}, {0x105, "stvec"}, {0x140, "sscratch"}, {0x141, "sepc"},
    {0x142, "scause"}, {0x180, "satp"}, {0x302, "medeleg"}, {0x303, "mideleg"},
    {0x320, "mcountinhibit"}, {0x3a0, "pmpcfg0"}, {0x3b0, "pmpaddr0"}, {0x744, "mnstatus"},
    {0x7a0, "tselect"}, {0x7b0, "dcsr"},
};

const Row* find(uint32_t insn) {
    for (const Row& row : TABLE)
        if ((insn & row.mask) == row.match) return &row;
    return nullptr;
}

std::string printed(const char* format, ...) {                   // 和 printf 一样，但结果是字符串
    char text[64];
    va_list args;
    va_start(args, format);
    std::vsnprintf(text, sizeof text, format, args);
    va_end(args);
    return text;
}

std::string fence_set(uint32_t four_bits) {
    std::string out;
    for (int i = 0; i < 4; i++)
        if (four_bits >> (3 - i) & 1) out += "iorw"[i];
    return out.empty() ? "0" : out;
}

std::string operand(char kind, uint32_t insn, uint32_t pc) {
    switch (kind) {
    case 'd': return REG_NAME[bits(insn, 11, 7)];
    case 's': return REG_NAME[bits(insn, 19, 15)];
    case 't': return REG_NAME[bits(insn, 24, 20)];
    case 'i': return std::to_string(int32_t(imm_i(insn)));
    case 'S': return std::to_string(int32_t(imm_s(insn)));
    case 'u': return printed("0x%x", insn >> 12);
    case 'h': return std::to_string(bits(insn, 24, 20));
    case 'z': return std::to_string(bits(insn, 19, 15));
    case 'b': return printed("0x%x", pc + imm_b(insn));
    case 'j': return printed("0x%x", pc + imm_j(insn));
    case 'c': return csr_name(insn >> 20) ? csr_name(insn >> 20) : printed("0x%x", insn >> 20);
    case 'p': return fence_set(bits(insn, 27, 24)) + ", " + fence_set(bits(insn, 23, 20));
    default:  return std::string(1, kind);
    }
}
}  // namespace

const char* csr_name(uint32_t num) {
    for (const auto& c : CSRS)
        if (c.num == num) return c.name;
    return nullptr;
}

const char* cause_name(uint32_t cause) {
    switch (cause) {
    case EXC_FETCH_MISALIGNED: return "取指地址未对齐";
    case EXC_FETCH_FAULT:      return "取指访问错误";
    case EXC_ILLEGAL:          return "非法指令";
    case EXC_BREAKPOINT:       return "断点";
    case EXC_LOAD_MISALIGNED:  return "读地址未对齐";
    case EXC_LOAD_FAULT:       return "读访问错误";
    case EXC_STORE_MISALIGNED: return "写地址未对齐";
    case EXC_STORE_FAULT:      return "写访问错误";
    case EXC_ECALL_U:          return "U 态的 ecall";
    case EXC_ECALL_M:          return "M 态的 ecall";
    case INTERRUPT | IRQ_SOFT:  return "软件中断";
    case INTERRUPT | IRQ_TIMER: return "定时器中断";
    case INTERRUPT | IRQ_EXT:   return "外部中断";
    default:                   return "未知的原因";
    }
}

const char* insn_name(uint32_t insn) {
    const char* name = nullptr;
    if ((insn & 3) != 3) return expand_rvc(insn & 0xffff, &name) ? name : nullptr;
    const Row* row = find(insn);
    return row ? row->name : nullptr;
}

std::string disasm(uint32_t insn, uint32_t pc) {
    const char *name = nullptr, *format = "";
    uint32_t full = insn;                                        // 压缩指令：操作数从等价的 32 位指令里取
    if ((insn & 3) != 3) full = expand_rvc(insn & 0xffff, &name, &format);
    else if (const Row* row = find(insn)) name = row->name, format = row->format;
    const bool wide = (insn & 3) == 3 || insn >> 16;
    if (!name) return printed(wide ? ".word 0x%08x" : ".half 0x%04x", insn);
    std::string text = name;
    static const char* const ORDER[] = {"", ".rl", ".aq", ".aqrl"};
    if ((insn & 0x7f) == OP_AMO) text += ORDER[bits(insn, 26, 25)];
    if (*format) text += ' ';
    for (; *format; format++) text += operand(*format, full, pc);
    return text;
}

std::string trace_text(uint64_t number, const Retire& r) {
    char head[200];
    const int digits = (r.insn & 3) == 3 ? 8 : 4;                // 压缩指令只显示 4 位十六进制数
    std::snprintf(head, sizeof head, "%6llu  %08x  %*s%0*x  %-28s", (unsigned long long)number,
                  r.pc, 8 - digits, "", digits, r.insn, disasm(r.insn, r.pc).c_str());
    std::string text = head;
    if (r.intr) text += std::string(" ") + (r.trap ? "中断入口" : cause_name(r.cause)) + " ";
    if (r.trap) text += std::string(" 异常：") + cause_name(r.cause) + " ";
    if (r.rd) text += printed(" %s = %08x ", REG_NAME[r.rd], r.rd_data);
    const int width = r.mem_wmask == 15 ? 8 : r.mem_wmask == 3 ? 4 : 2;
    if (r.mem_wmask) text += printed(" mem[%08x] = %0*x ", r.mem_addr, width, r.mem_wdata);
    if (!r.trap && (r.insn == 0x00100073 || r.insn == 0x9002)) text += " 停机";
    else if (r.trap || r.next_pc != r.pc + digits / 2) text += printed(" 跳到 %08x", r.next_pc);
    text.erase(text.find_last_not_of(' ') + 1);
    return text;
}

std::string retire_line(const Retire& r) {
    char text[96];
    std::snprintf(text, sizeof text, "%08x %08x x%02u %08x %08x %x %08x", r.pc, r.insn, r.rd,
                  r.rd_data, r.mem_wmask ? r.mem_addr : 0, r.mem_wmask, r.mem_wdata);
    std::string line = text;
    if (r.trap) line += printed(" T%x", r.cause);
    if (r.intr) line += r.trap ? " I" : printed(" I%x", r.cause & ~INTERRUPT);
    return line;
}
