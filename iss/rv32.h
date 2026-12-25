// rv32.h —— 指令集模拟器（ISS）的全部数据结构。
//
// 它不模拟任何电路，只按《RISC-V 指令集手册》的定义一条一条地执行指令，结果就是“标准答案”。
//   Bus     地址空间：一片 RAM 和几个设备（定时器 CLINT、中断控制器 PLIC、串口、关机口）
//   Hart    处理器：32 个寄存器、pc、CSR；step() 执行一条指令，返回一份退休记录
//   Retire  退休记录：这条指令对外可见的全部变化，字段和 rv_pkg::retire_t 一一对应
// 支持 RV32IMAC_Zicsr_Zifencei_Zicntr，M 态和 U 态，精确异常；每个扩展都可以单独关掉。
#pragma once
#include <cstdint>
#include <deque>
#include <functional>
#include <string>
#include <vector>

// ── 从机器码里取一段位、做符号扩展、拼出五种立即数 ──
inline uint32_t bits(uint32_t v, int hi, int lo) { return (v >> lo) & ((2u << (hi - lo)) - 1); }
inline uint32_t sext(uint32_t v, int n) { return uint32_t(int32_t(v << (32 - n)) >> (32 - n)); }
inline uint32_t imm_i(uint32_t i) { return sext(i >> 20, 12); }
inline uint32_t imm_s(uint32_t i) { return sext(bits(i, 31, 25) << 5 | bits(i, 11, 7), 12); }
inline uint32_t imm_u(uint32_t i) { return i & 0xfffff000; }
inline uint32_t imm_b(uint32_t i) {
    return sext(i >> 31 << 12 | bits(i, 7, 7) << 11 | bits(i, 30, 25) << 5
                | bits(i, 11, 8) << 1, 13);
}
inline uint32_t imm_j(uint32_t i) {
    return sext(i >> 31 << 20 | bits(i, 19, 12) << 12 | bits(i, 20, 20) << 11
                | bits(i, 30, 21) << 1, 21);
}

// ── opcode：指令的最低 7 位 ──
enum : uint32_t {
    OP_LOAD = 0x03, OP_MISC_MEM = 0x0f, OP_IMM = 0x13, OP_AUIPC = 0x17, OP_STORE = 0x23,
    OP_AMO = 0x2f, OP_REG = 0x33, OP_LUI = 0x37, OP_BRANCH = 0x63, OP_JALR = 0x67,
    OP_JAL = 0x6f, OP_SYSTEM = 0x73, OP_CUSTOM0 = 0x0b, OP_CUSTOM1 = 0x2b,
};
// ── mcause 的值：异常的编号；中断的编号加上最高位 ──
enum : uint32_t {
    EXC_FETCH_MISALIGNED = 0, EXC_FETCH_FAULT = 1, EXC_ILLEGAL = 2, EXC_BREAKPOINT = 3,
    EXC_LOAD_MISALIGNED = 4, EXC_LOAD_FAULT = 5, EXC_STORE_MISALIGNED = 6, EXC_STORE_FAULT = 7,
    EXC_ECALL_U = 8, EXC_ECALL_M = 11,
    INTERRUPT = 0x80000000, IRQ_SOFT = 3, IRQ_TIMER = 7, IRQ_EXT = 11,
};
// ── mip / mie 和 mstatus 里的位，两个特权级 ──
constexpr uint32_t MIP_SOFT = 1 << 3, MIP_TIMER = 1 << 7, MIP_EXT = 1 << 11, MIP_ALL = 0x888;
constexpr uint32_t MSTATUS_MIE = 1 << 3, MSTATUS_MPIE = 1 << 7, MSTATUS_MPP = 3 << 11;
constexpr uint32_t MSTATUS_MPRV = 1 << 17, MSTATUS_TW = 1 << 21;
constexpr uint32_t PRIV_U = 0, PRIV_M = 3;
// ── CSR 的编号（只列这里实现的）──
enum : uint32_t {
    CSR_MSTATUS = 0x300, CSR_MISA = 0x301, CSR_MIE = 0x304, CSR_MTVEC = 0x305,
    CSR_MCOUNTEREN = 0x306, CSR_MENVCFG = 0x30a, CSR_MSTATUSH = 0x310, CSR_MSCRATCH = 0x340,
    CSR_MEPC = 0x341, CSR_MCAUSE = 0x342, CSR_MTVAL = 0x343, CSR_MIP = 0x344,
    CSR_MCYCLE = 0xb00, CSR_MINSTRET = 0xb02, CSR_MCYCLEH = 0xb80, CSR_MINSTRETH = 0xb82,
    CSR_CYCLE = 0xc00, CSR_TIME = 0xc01, CSR_INSTRET = 0xc02,
    CSR_CYCLEH = 0xc80, CSR_TIMEH = 0xc81, CSR_INSTRETH = 0xc82,
    CSR_MVENDORID = 0xf11, CSR_MARCHID = 0xf12, CSR_MIMPID = 0xf13, CSR_MHARTID = 0xf14,
    CSR_MCONFIGPTR = 0xf15,
};

// 一段设备地址。OTHER 是占位：读出 0、写入丢弃（逐条对照时，读到什么听处理器的）
struct Device {
    enum Kind { FINISHER, CLINT, PLIC, UART, OTHER } kind;
    uint32_t base, size;
};

struct Config {
    bool m = true, a = true, c = true;       // 扩展：乘除、原子、压缩指令
    bool zicsr = true;                       // CSR 和 trap；关掉以后，任何异常都直接停机报错
    bool zifencei = true, zicntr = true;     // fence.i；cycle / time / instret
    bool u = true;                           // 用户态
    bool ebreak_halts = false;               // ebreak 停机（小地图），而不是断点异常
    bool misaligned = false;                 // 硬件直接完成不对齐的 load / store（默认引发异常）
    bool sc_may_fail = false;                // 逐条对照时允许处理器的 sc 无故失败（规范允许；默认从严）
    uint32_t ram_base = 0x80000000, ram_size = 64 << 20, reset_pc = 0x80000000;
    uint32_t time_div = 1;                   // 每执行这么多条指令，mtime 加 1
    std::vector<Device> devices = {
        {Device::FINISHER, 0x00100000, 0x1000}, {Device::CLINT, 0x02000000, 0x10000},
        {Device::PLIC, 0x0c000000, 0x400000}, {Device::UART, 0x10000000, 0x100}};
    // 自定义指令（custom-0、custom-1）：认识就返回 true，结果放进 rd。不设，它们就是非法指令
    std::function<bool(uint32_t insn, uint32_t rs1, uint32_t rs2, uint32_t& rd)> custom;

    static Config platform() { return {}; }  // 大地图：和 QEMU virt 相同的地址，全部扩展
    static Config small();                   // 小地图：64 KiB RAM 从 0 开始，只有 RV32I，ebreak 停机
    bool set_isa(const std::string& isa);    // 例如 "rv32imacu_zicsr_zifencei_zicntr"，u 表示有用户态
    uint32_t misa() const { return 0x40000100 | m << 12 | a << 0 | c << 2 | u << 20; }
};

struct Retire {
    uint32_t pc = 0, insn = 0, next_pc = 0;  // 压缩指令的机器码在低 16 位，高 16 位是 0
    uint32_t rs1 = 0, rs1_data = 0;          // 读的寄存器和读到的值；没用到就是 0
    uint32_t rs2 = 0, rs2_data = 0;
    uint32_t rd = 0, rd_data = 0;            // 写的寄存器和写进去的值；没写就是 0
    uint32_t mem_addr = 0;
    uint32_t mem_rmask = 0, mem_wmask = 0;   // 读 / 写了几个字节：1、3 或 15（二进制 0001、0011、1111）
    uint32_t mem_rdata = 0, mem_wdata = 0;   // 都已移到最低位；读到的是符号扩展之前的样子
    uint32_t trap = 0;                       // 这条指令引发了异常，没有生效
    uint32_t intr = 0;                       // 这条指令是中断 handler 的第一条
    uint32_t cause = 0;                      // trap 或 intr 为 1 时写进 mcause 的值（都为 1 时是异常的）
};

class Bus {
public:
    explicit Bus(const Config& c) : cfg(c), ram(c.ram_size + 4) {}   // 多 4 字节：读最后一个字节时也能整字地取
    const Config cfg;
    std::vector<uint8_t> ram;
    uint32_t mip = 0;                        // 三根中断线此刻的值，位置和 CSR mip 相同
    uint64_t mtime = 0, mtimecmp = ~0ull;
    std::deque<uint8_t> uart_rx;             // 等着程序来读的输入（放进去之后要调用 update_irq）
    std::string uart_tx;                     // 程序发出、还没有被取走的输出
    bool finished = false;                   // 程序写了关机口
    int exit_code = 0;

    bool in_ram(uint32_t addr, uint32_t size) const {
        return addr - cfg.ram_base <= cfg.ram_size - size;
    }
    uint8_t* at(uint32_t addr) { return &ram[addr - cfg.ram_base]; }
    const Device* device(uint32_t addr) const;                       // 地址属于哪个设备；都不是返回 nullptr
    uint32_t read(const Device& d, uint32_t addr);
    void write(const Device& d, uint32_t addr, uint32_t size, uint32_t value);
    void tick() {                            // 每执行一条指令调用一次
        if (++ticks < cfg.time_div) return;
        ticks = 0;
        if (++mtime >= mtimecmp) mip |= MIP_TIMER;
    }
    void update_irq();                       // 设备的状态变了：重新算 mip
    // 装载 ELF、.hex（$readmemh 格式），其余按二进制；后两种放到 addr。ELF 的入口地址写进 entry
    bool load_file(const std::string& path, uint32_t addr, uint32_t& entry, std::string& error);

private:
    uint32_t ticks = 0, msip = 0;
    uint32_t plic_prio[32] = {}, plic_enable = 0, plic_claimed = 0, plic_threshold = 0;
    uint8_t uart_reg[8] = {}, uart_div[2] = {};                      // 写进串口各寄存器的值
    bool uart_thre = false;                  // “发送寄存器空了”这个中断还没有被读走
    uint32_t read_word(const Device& d, uint32_t offset);
    void write_word(const Device& d, uint32_t offset, uint32_t value);
    uint32_t plic_best() const;              // 该先处理的中断源；没有就是 0
    uint32_t uart_cause() const;
    uint32_t uart_read(uint32_t reg);
    void uart_write(uint32_t reg, uint8_t value);
};

class Hart {
public:
    Hart(const Config& c, Bus& b) : cfg(c), bus(b), pc(c.reset_pc) {}
    const Config cfg;
    Bus& bus;
    // 体系结构状态
    uint32_t x[32] = {}, pc, priv = PRIV_M;
    uint32_t mstatus = MSTATUS_MPP, mie = 0, mtvec = 0, mscratch = 0;
    uint32_t mepc = 0, mcause = 0, mtval = 0, mcounteren = 0;
    uint64_t mcycle = 0, minstret = 0;
    bool reserved = false;                   // lr 留下的预约，以及它的地址
    uint32_t reserved_addr = 0;
    // 模拟器自己的记录
    uint64_t count = 0;                      // step() 的次数（引发异常的指令也算）
    uint64_t sc_failed_early = 0;            // 处理器的 sc 无故失败了几次（只在 cfg.sc_may_fail 时会有）
    uint32_t written = 1;                    // 程序写过哪些寄存器（没写过的在硬件里是不确定的值）
    bool halted = false, waiting = false;    // 停机了；刚执行过 wfi
    std::string error;                       // 因为出错停机时的说明（只在没有 zicsr 时出现）

    // 执行一条指令。dut 不为空时是逐条对照：设备和时间读出什么，听处理器这份记录的；
    // dut_irq 是处理器在这条指令之前响应的中断的编号（0 = 没有）
    const Retire& step(const Retire* dut = nullptr, uint32_t dut_irq = 0);
    bool csr_read(uint32_t num, uint32_t& value) const;              // 没有这个 CSR 或特权级不够时返回 false
    uint32_t pending_interrupt() const;      // 现在该响应的中断的编号；没有就是 0

private:
    Retire r;                                // 正在填写的退休记录
    const Retire* dut = nullptr;
    uint32_t tval = 0;
    bool cycle_written = false, instret_written = false;
    bool fetch(uint32_t& insn);
    void execute(uint32_t insn);
    void execute_system(uint32_t insn);
    void execute_amo(uint32_t insn);
    bool load(uint32_t addr, uint32_t size, uint32_t& value);
    bool store(uint32_t addr, uint32_t size, uint32_t value);
    bool jump(uint32_t target);
    void set_rd(uint32_t rd, uint32_t value) { if (rd) r.rd = rd, r.rd_data = value; }
    void csr_write(uint32_t num, uint32_t value);
    bool raise(uint32_t cause, uint32_t tval);                       // 登记一个异常；总是返回 false
    void enter_trap(uint32_t cause, uint32_t tval);
};

// 16 位指令 → 等价的 32 位指令；不合法返回 0。name、format 是反汇编要用的
uint32_t expand_rvc(uint32_t c, const char** name = nullptr, const char** format = nullptr);
extern const char* const REG_NAME[32];
std::string disasm(uint32_t insn, uint32_t pc);          // 反汇编；不认识的写成 .word
const char* insn_name(uint32_t insn);                    // 助记符；不认识返回 nullptr
const char* csr_name(uint32_t num);                      // 没有名字返回 nullptr
const char* cause_name(uint32_t cause);
// 给人看的一行：第几条（number，从 1 数起） pc 机器码 反汇编 改了什么
std::string trace_text(uint64_t number, const Retire& r);
std::string retire_line(const Retire& r);                // 给程序比较的一行，和 rvsim.py --lines 相同
