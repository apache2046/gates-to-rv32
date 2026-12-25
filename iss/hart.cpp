// hart.cpp —— 处理器：取指、译码、执行、trap。读这个文件时，旁边放一份《RISC-V 指令集手册》。
#include "rv32.h"

#include <cstdio>
#include <cstring>

namespace {

uint32_t alu(uint32_t f3, bool alt, uint32_t a, uint32_t b) {    // alt：funct7 = 0x20 的版本（sub、sra）
    switch (f3) {
    case 0:  return alt ? a - b : a + b;
    case 1:  return a << (b & 31);
    case 2:  return int32_t(a) < int32_t(b);
    case 3:  return a < b;
    case 4:  return a ^ b;
    case 5:  return alt ? uint32_t(int32_t(a) >> (b & 31)) : a >> (b & 31);
    case 6:  return a | b;
    default: return a & b;
    }
}

uint32_t muldiv(uint32_t f3, uint32_t a, uint32_t b) {
    const int64_t sa = int32_t(a), sb = int32_t(b);
    switch (f3) {
    case 0:  return a * b;
    case 1:  return uint64_t(sa * sb) >> 32;
    case 2:  return uint64_t(sa * int64_t(b)) >> 32;             // mulhsu：a 有符号，b 无符号
    case 3:  return uint64_t(a) * b >> 32;
    case 4:  return b ? uint32_t(sa / sb) : ~0u;                 // 用 64 位来除：-2^31 / -1 不会溢出，
    case 5:  return b ? a / b : ~0u;                             // 截断后正是规定的 0x80000000
    case 6:  return b ? uint32_t(sa % sb) : a;
    default: return b ? a % b : a;
    }
}

// AMO 的运算；f5 是机器码的 [31:27] 位。不是合法的 AMO 就返回 false
bool amo(uint32_t f5, uint32_t m, uint32_t b, uint32_t& result) {
    switch (f5) {
    case 0x01: result = b; return true;
    case 0x00: result = m + b; return true;
    case 0x04: result = m ^ b; return true;
    case 0x0c: result = m & b; return true;
    case 0x08: result = m | b; return true;
    case 0x10: result = int32_t(m) < int32_t(b) ? m : b; return true;
    case 0x14: result = int32_t(m) > int32_t(b) ? m : b; return true;
    case 0x18: result = m < b ? m : b; return true;
    case 0x1c: result = m > b ? m : b; return true;
    default:   return false;
    }
}

// 16 位指令只有 65536 种写法：启动时全部翻译好，执行时查表
const std::vector<uint32_t> RVC_TABLE = [] {
    std::vector<uint32_t> t(65536);
    for (uint32_t c = 0; c < 65536; c++) t[c] = expand_rvc(c);
    return t;
}();

uint32_t mask_of(uint32_t size) { return size == 4 ? ~0u : (1u << 8 * size) - 1; }

}  // namespace

// ───────────────────────────── 一条指令的一生 ─────────────────────────────
const Retire& Hart::step(const Retire* dut_record, uint32_t dut_irq) {
    dut = dut_record;
    r = Retire{};
    waiting = cycle_written = instret_written = false;

    // 1. 中断：在取指之前检查。响应中断，就是把 pc 换成 handler 的入口，再照常取指
    if (const uint32_t irq = dut ? dut_irq : pending_interrupt()) {
        enter_trap(INTERRUPT | irq, 0);
        r.intr = 1;
        r.cause = INTERRUPT | irq;
    }

    // 2. 取指、执行。execute() 填写退休记录；中途有异常的话，raise() 会把 r.trap 置 1
    uint32_t insn;
    r.pc = pc;
    if (fetch(insn)) execute(insn);

    // 3. 生效：没有异常才改寄存器和 pc；有异常就一样都不改，转去 handler
    if (r.trap) {
        enter_trap(r.cause, tval);
        r.next_pc = pc;
    } else {
        if (r.rd) x[r.rd] = r.rd_data, written |= 1u << r.rd;
        pc = r.next_pc;
        if (!instret_written) minstret++;                        // 引发异常的指令不算“退休”
    }
    if (!cycle_written) mcycle++;                                // 模拟器没有真正的时钟：一条指令算一个周期
    bus.tick();
    count++;
    return r;
}

// 指令可能只有 2 字节，所以按半字取：先取低半字，最低两位是 11 才需要高半字
bool Hart::fetch(uint32_t& insn) {
    uint16_t low;
    if (!bus.in_ram(pc, 2)) return raise(EXC_FETCH_FAULT, pc);
    std::memcpy(&low, bus.at(pc), 2);
    if (cfg.c && (low & 3) != 3) {
        r.insn = low;
        r.next_pc = pc + 2;
        insn = RVC_TABLE[low];
        return insn ? true : raise(EXC_ILLEGAL, low);
    }
    if (!bus.in_ram(pc + 2, 2)) return raise(EXC_FETCH_FAULT, pc + 2);
    std::memcpy(&insn, bus.at(pc), 4);
    r.insn = insn;
    r.next_pc = pc + 4;
    return true;
}

void Hart::execute(uint32_t insn) {
    const uint32_t f3 = bits(insn, 14, 12), f7 = insn >> 25;
    const uint32_t rd = bits(insn, 11, 7), rs1 = bits(insn, 19, 15), rs2 = bits(insn, 24, 20);
    const uint32_t a = x[rs1], b = x[rs2], link = r.next_pc;     // link：顺序的下一条，pc + 4 或 pc + 2
    const auto read_rs1 = [&] { r.rs1 = rs1, r.rs1_data = a; };  // 记下“这条指令读了它”
    const auto read_rs2 = [&] { r.rs2 = rs2, r.rs2_data = b; };

    switch (insn & 0x7f) {
    case OP_LUI:
        return set_rd(rd, imm_u(insn));
    case OP_AUIPC:
        return set_rd(rd, pc + imm_u(insn));
    case OP_JAL:
        if (jump(pc + imm_j(insn))) set_rd(rd, link);
        return;
    case OP_JALR:
        if (f3 != 0) break;
        read_rs1();
        if (jump((a + imm_i(insn)) & ~1u)) set_rd(rd, link);
        return;
    case OP_BRANCH: {
        if (f3 == 2 || f3 == 3) break;
        read_rs1(), read_rs2();
        const bool yes = f3 < 4 ? a == b : f3 < 6 ? int32_t(a) < int32_t(b) : a < b;
        // funct3 最低位表示取反：beq / bne、blt / bge
        if (yes != (f3 & 1)) jump(pc + imm_b(insn));
        return;
    }
    case OP_LOAD: {
        if (f3 == 3 || f3 > 5) break;
        const uint32_t size = 1u << (f3 & 3);
        uint32_t v;
        read_rs1();
        if (load(a + imm_i(insn), size, v)) set_rd(rd, f3 < 2 ? sext(v, 8 * size) : v);
        return;
    }
    case OP_STORE:
        if (f3 > 2) break;
        read_rs1(), read_rs2();
        store(a + imm_s(insn), 1u << f3, b);
        return;
    case OP_IMM:
        if (f3 == 1 || f3 == 5) {                                // 移位：高 7 位是规定的值，低 5 位是移位量
            if (f7 != 0 && !(f3 == 5 && f7 == 0x20)) break;
            read_rs1();
            return set_rd(rd, alu(f3, f7 == 0x20, a, rs2));
        }
        read_rs1();
        return set_rd(rd, alu(f3, false, a, imm_i(insn)));
    case OP_REG:
        if (f7 != 0 && !(f7 == 1 && cfg.m) && !(f7 == 0x20 && (f3 == 0 || f3 == 5))) break;
        read_rs1(), read_rs2();
        return set_rd(rd, f7 == 1 ? muldiv(f3, a, b) : alu(f3, f7 == 0x20, a, b));
    case OP_MISC_MEM:                                            // 模拟器按次序做完每件事：fence 和 fence.i 无事可做
        if (f3 == 0 || (f3 == 1 && cfg.zifencei)) return;
        break;
    case OP_AMO:
        return execute_amo(insn);
    case OP_SYSTEM:
        return execute_system(insn);
    case OP_CUSTOM0:
    case OP_CUSTOM1: {
        uint32_t v = 0;
        if (!cfg.custom || !cfg.custom(insn, a, b, v)) break;
        read_rs1(), read_rs2();
        return set_rd(rd, v);
    }
    }
    raise(EXC_ILLEGAL, r.insn);
}

// ───────────────────────────── 跳转与访存 ─────────────────────────────
bool Hart::jump(uint32_t target) {                               // 没有 C 扩展时，指令必须 4 字节对齐
    if (!cfg.c && (target & 2)) return raise(EXC_FETCH_MISALIGNED, target);
    r.next_pc = target;
    return true;
}

bool Hart::load(uint32_t addr, uint32_t size, uint32_t& value) {
    if ((addr & (size - 1)) && !cfg.misaligned) return raise(EXC_LOAD_MISALIGNED, addr);
    if (bus.in_ram(addr, size)) std::memcpy(&value, bus.at(addr), 4);
    else if (const Device* d = bus.device(addr)) value = dut ? dut->mem_rdata : bus.read(*d, addr);
    else return raise(EXC_LOAD_FAULT, addr);
    value &= mask_of(size);
    r.mem_addr = addr, r.mem_rmask = (1u << size) - 1, r.mem_rdata = value;
    return true;
}

bool Hart::store(uint32_t addr, uint32_t size, uint32_t value) {
    value &= mask_of(size);
    if ((addr & (size - 1)) && !cfg.misaligned) return raise(EXC_STORE_MISALIGNED, addr);
    if (bus.in_ram(addr, size)) {
        if (size == 4) std::memcpy(bus.at(addr), &value, 4);
        else if (size == 2) std::memcpy(bus.at(addr), &value, 2);
        else *bus.at(addr) = uint8_t(value);
    } else if (const Device* d = bus.device(addr)) {
        if (!dut) bus.write(*d, addr, size, value);              // 逐条对照时设备归处理器那边管，这里只核对
    } else {
        return raise(EXC_STORE_FAULT, addr);
    }
    r.mem_addr = addr, r.mem_wmask = (1u << size) - 1, r.mem_wdata = value;
    return true;
}

// lr / sc / amo：只能用在 RAM 上，地址必须对齐。lr 的异常算读的，其余都算写的
void Hart::execute_amo(uint32_t insn) {
    const uint32_t f5 = insn >> 27, rs1 = bits(insn, 19, 15), rs2 = bits(insn, 24, 20);
    const uint32_t rd = bits(insn, 11, 7), addr = x[rs1], b = x[rs2];
    const bool lr = f5 == 0x02 && rs2 == 0, sc = f5 == 0x03;
    uint32_t old, value;
    if (!cfg.a || bits(insn, 14, 12) != 2 || !(lr || sc || amo(f5, 0, 0, value))) {
        raise(EXC_ILLEGAL, r.insn);
    } else if (addr & 3) {
        raise(lr ? EXC_LOAD_MISALIGNED : EXC_STORE_MISALIGNED, addr);
    } else if (!bus.in_ram(addr, 4)) {
        raise(lr ? EXC_LOAD_FAULT : EXC_STORE_FAULT, addr);
    } else if (sc) {
        bool ok = reserved && reserved_addr == addr;
        reserved = false;                                        // 不管成不成功，预约都用掉了
        if (ok && dut && cfg.sc_may_fail && !dut->mem_wmask) ok = false, sc_failed_early++;
        if (ok) store(addr, 4, b);
        set_rd(rd, !ok);
    } else {
        load(addr, 4, old);
        if (lr) reserved = true, reserved_addr = addr;
        else amo(f5, old, b, value), store(addr, 4, value);
        set_rd(rd, old);
    }
    r.rs1 = rs1, r.rs1_data = addr;
    if (!lr) r.rs2 = rs2, r.rs2_data = b;
}

// ───────────────────────────── 系统指令与 CSR ─────────────────────────────
void Hart::execute_system(uint32_t insn) {
    const uint32_t f3 = bits(insn, 14, 12), rd = bits(insn, 11, 7), rs1 = bits(insn, 19, 15);
    const uint32_t num = insn >> 20;                             // CSR 的编号
    if (insn == 0x00000073) {                                    // ecall
        raise(priv == PRIV_M ? EXC_ECALL_M : EXC_ECALL_U, 0);
    } else if (insn == 0x00100073) {                             // ebreak
        if (!cfg.ebreak_halts) { raise(EXC_BREAKPOINT, 0); return; }
        halted = true;
        r.next_pc = pc;
    } else if (insn == 0x30200073 && cfg.zicsr && priv == PRIV_M) {      // mret：把进 trap 时压下的两样东西弹回来
        priv = mstatus & MSTATUS_MPP ? PRIV_M : PRIV_U;
        mstatus = (mstatus & (MSTATUS_TW | (priv == PRIV_M ? MSTATUS_MPRV : 0))) | MSTATUS_MPIE
                | (mstatus & MSTATUS_MPIE ? MSTATUS_MIE : 0) | (cfg.u ? 0 : MSTATUS_MPP);
        r.next_pc = mepc;
    } else if (insn == 0x10500073 && cfg.zicsr && (priv == PRIV_M || !(mstatus & MSTATUS_TW))) {
        waiting = true;                                          // wfi：当作空操作；主循环看到 waiting 会把时间拨快
    } else if ((f3 & 3) != 0 && cfg.zicsr) {                     // csrrw 1、csrrs 2、csrrc 3，加 4：立即数
        const uint32_t op = f3 & 3, src = f3 & 4 ? rs1 : x[rs1];
        const bool writes = op == 1 || rs1 != 0;                 // csrrs、csrrc 的 rs1 是 x0 时只读不写
        uint32_t old;
        if (!csr_read(num, old) || (writes && num >> 10 == 3)) { // 编号 0xc00 以上的只读
            raise(EXC_ILLEGAL, r.insn);
            return;
        }
        if (dut && rd) {                                         // 逐条对照：时间和中断线以处理器读到的为准
            const uint32_t n = num & ~0x80u;                     // 高半寄存器的编号多 0x80
            if (n == CSR_MCYCLE || n == CSR_CYCLE || n == CSR_TIME) old = dut->rd_data;
            if (num == CSR_MIP) old = dut->rd_data & MIP_ALL;
        }
        if (!(f3 & 4)) r.rs1 = rs1, r.rs1_data = src;
        if (writes) csr_write(num, op == 1 ? src : op == 2 ? old | src : old & ~src);
        set_rd(rd, old);
    } else {
        raise(EXC_ILLEGAL, r.insn);
    }
}

bool Hart::csr_read(uint32_t num, uint32_t& v) const {
    if (bits(num, 9, 8) > priv) return false;                    // 编号的 [9:8] 位就是最低需要的特权级
    v = 0;
    switch (num) {
    case CSR_MSTATUS:    v = mstatus; return true;
    case CSR_MISA:       v = cfg.misa(); return true;
    case CSR_MIE:        v = mie; return true;
    case CSR_MIP:        v = bus.mip; return true;
    case CSR_MTVEC:      v = mtvec; return true;
    case CSR_MSCRATCH:   v = mscratch; return true;
    case CSR_MEPC:       v = mepc; return true;
    case CSR_MCAUSE:     v = mcause; return true;
    case CSR_MTVAL:      v = mtval; return true;
    case CSR_MCOUNTEREN: v = mcounteren; return cfg.u;
    case CSR_MENVCFG:    return cfg.u;                           // 有用户态就必须有它，但每一位都可以固定为 0
    case CSR_MSTATUSH: case CSR_MVENDORID: case CSR_MARCHID: case CSR_MIMPID: case CSR_MHARTID:
    case CSR_MCONFIGPTR: return true;                            // 必须存在，读出 0
    case CSR_MCYCLE:     v = uint32_t(mcycle); return true;
    case CSR_MCYCLEH:    v = uint32_t(mcycle >> 32); return true;
    case CSR_MINSTRET:   v = uint32_t(minstret); return true;
    case CSR_MINSTRETH:  v = uint32_t(minstret >> 32); return true;
    case CSR_CYCLE: case CSR_TIME: case CSR_INSTRET:
    case CSR_CYCLEH: case CSR_TIMEH: case CSR_INSTRETH: {
        if (!cfg.zicntr || (priv == PRIV_U && !(mcounteren >> (num & 3) & 1))) return false;
        const uint64_t t = (num & 3) == 0 ? mcycle : (num & 3) == 1 ? bus.mtime : minstret;
        v = uint32_t(num & 0x80 ? t >> 32 : t);
        return true;
    }
    }
    // 性能计数器 mhpmcounter3 – 31（和高半）、事件选择 mhpmevent3 – 31：规范要求存在，允许固定读出 0
    const uint32_t group = num & ~31u;
    return (num & 31) >= 3 && (group == 0xb00 || group == 0xb80 || group == 0x320);
}

void Hart::csr_write(uint32_t num, uint32_t value) {             // 走到这里，说明这个 CSR 存在，而且可以写
    const auto low = [&](uint64_t old) { return old >> 32 << 32 | value; };
    const auto high = [&](uint64_t old) { return uint64_t(value) << 32 | uint32_t(old); };
    const uint32_t keep = MSTATUS_MIE | MSTATUS_MPIE | (cfg.u ? MSTATUS_MPRV | MSTATUS_TW : 0);
    const bool machine = (value & MSTATUS_MPP) == MSTATUS_MPP || !cfg.u;
    switch (num) {                                               // MPP 只能是 M 或 U：写 11 得到 M，写别的都得到 U
    case CSR_MSTATUS:    mstatus = (value & keep) | (machine ? MSTATUS_MPP : 0); break;
    case CSR_MIE:        mie = value & MIP_ALL; break;
    case CSR_MTVEC:      mtvec = value & ~2u; break;             // 位 0：直接模式 / 向量模式
    case CSR_MSCRATCH:   mscratch = value; break;
    case CSR_MEPC:       mepc = value & (cfg.c ? ~1u : ~3u); break;
    case CSR_MCAUSE:     mcause = value; break;
    case CSR_MTVAL:      mtval = value; break;
    case CSR_MCOUNTEREN: mcounteren = value & 7; break;
    case CSR_MCYCLE:     mcycle = low(mcycle), cycle_written = true; break;
    case CSR_MCYCLEH:    mcycle = high(mcycle), cycle_written = true; break;
    case CSR_MINSTRET:   minstret = low(minstret), instret_written = true; break;
    case CSR_MINSTRETH:  minstret = high(minstret), instret_written = true; break;
    default: break;                                              // misa、mip、mhpm… 等：可以写，但写不进去
    }
}

// ───────────────────────────── trap ─────────────────────────────
uint32_t Hart::pending_interrupt() const {
    const uint32_t p = bus.mip & mie;
    if (p == 0 || (priv == PRIV_M && !(mstatus & MSTATUS_MIE))) return 0;    // 在 U 态时，M 态的中断总是开着的
    return p & MIP_EXT ? IRQ_EXT : p & MIP_SOFT ? IRQ_SOFT : IRQ_TIMER;      // 优先级：外部 > 软件 > 定时器
}

bool Hart::raise(uint32_t cause, uint32_t value) {
    r.trap = 1;
    r.cause = cause;
    tval = value;
    return false;
}

void Hart::enter_trap(uint32_t cause, uint32_t value) {
    if (!cfg.zicsr) {                                            // 没有 CSR，就没有 handler 可去：停机，说清原因
        char text[200];
        std::snprintf(text, sizeof text, "pc=0x%08x  %08x  %s：%s（mtval=0x%08x）", r.pc, r.insn,
                      disasm(r.insn, r.pc).c_str(), cause_name(cause), value);
        error = text;
        halted = true;
        return;
    }
    mepc = pc;
    mcause = cause;
    mtval = value;
    mstatus = (mstatus & (MSTATUS_TW | MSTATUS_MPRV)) | (mstatus & MSTATUS_MIE ? MSTATUS_MPIE : 0)
            | (priv == PRIV_M ? MSTATUS_MPP : 0);
    priv = PRIV_M;
    reserved = false;                                            // handler 可能碰过那个地址，预约作废
    pc = (mtvec & ~3u) + ((cause & INTERRUPT) && (mtvec & 1) ? 4 * (cause & 31) : 0);
}
