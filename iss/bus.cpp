// bus.cpp —— 处理器之外的东西：四个设备、程序的装载、配置。
#include "rv32.h"

#include <cstdlib>
#include <cstring>
#include <fstream>
#include <sstream>

namespace {
// 各设备里寄存器的偏移。CLINT、PLIC 的布局和 QEMU virt 相同
enum : uint32_t { MSIP = 0x0000, MTIMECMP = 0x4000, MTIME = 0xbff8 };
enum : uint32_t { PENDING = 0x1000, ENABLE = 0x2000, THRESHOLD = 0x200000, CLAIM = 0x200004 };
enum : uint32_t { RBR_THR = 0, IER = 1, IIR_FCR = 2, LCR = 3, LSR = 5, MSR = 6 };        // 16550 串口
enum : uint32_t { IIR_THRE = 2, IIR_RX = 4, IIR_NONE = 1 };      // IIR 的读数：发送寄存器空、有输入、没有中断
const uint32_t UART_SOURCE = 10;                                 // 串口是 PLIC 的第 10 号中断源

uint32_t half(uint64_t v, uint32_t offset) { return uint32_t(offset & 4 ? v >> 32 : v); }
void set_half(uint64_t& v, uint32_t offset, uint32_t w) {
    v = offset & 4 ? uint64_t(w) << 32 | uint32_t(v) : v >> 32 << 32 | w;
}
}  // namespace

const Device* Bus::device(uint32_t addr) const {
    for (const Device& d : cfg.devices)
        if (addr - d.base < d.size) return &d;
    return nullptr;
}

// 除串口以外，设备的寄存器都是 32 位的，应当用 lw / sw 访问；窄的读取出相应的字节，窄的写入不起作用
uint32_t Bus::read(const Device& d, uint32_t addr) {
    const uint32_t offset = addr - d.base;
    if (d.kind == Device::UART) return offset < 8 ? uart_read(offset) : 0;
    return read_word(d, offset & ~3u) >> 8 * (offset & 3);
}

void Bus::write(const Device& d, uint32_t addr, uint32_t size, uint32_t value) {
    const uint32_t offset = addr - d.base;
    if (d.kind == Device::UART && offset < 8) uart_write(offset, uint8_t(value));
    else if (size == 4) write_word(d, offset, value);
    update_irq();
}

uint32_t Bus::read_word(const Device& d, uint32_t offset) {
    if (d.kind == Device::CLINT) {
        if (offset == MSIP) return msip;
        if (offset - MTIMECMP < 8) return half(mtimecmp, offset);
        if (offset - MTIME < 8) return half(mtime, offset);
    } else if (d.kind == Device::PLIC) {
        if (offset < 4 * 32) return plic_prio[offset / 4];
        if (offset == PENDING) {
            const uint32_t lines = uart_cause() != IIR_NONE ? 1u << UART_SOURCE : 0;
            return lines & ~plic_claimed;
        }
        if (offset == ENABLE) return plic_enable;
        if (offset == THRESHOLD) return plic_threshold;
        if (offset == CLAIM) {                                   // 读出该处理的中断源的号；写回这个号之前，它不再请求
            const uint32_t id = plic_best();
            if (id) plic_claimed |= 1u << id;
            update_irq();
            return id;
        }
    }
    return 0;
}

void Bus::write_word(const Device& d, uint32_t offset, uint32_t value) {
    if (d.kind == Device::CLINT) {
        if (offset == MSIP) msip = value & 1;
        if (offset - MTIMECMP < 8) set_half(mtimecmp, offset, value);
        if (offset - MTIME < 8) set_half(mtime, offset, value);
    } else if (d.kind == Device::PLIC) {
        if (offset > 0 && offset < 4 * 32) plic_prio[offset / 4] = value & 7;
        if (offset == ENABLE) plic_enable = value & ~1u;
        if (offset == THRESHOLD) plic_threshold = value & 7;
        if (offset == CLAIM && value < 32) plic_claimed &= ~(1u << value);
    } else if (d.kind == Device::FINISHER && offset == 0) {      // 0x5555 正常关机，0x7777 重启（也当作结束），
        const uint32_t what = value & 0xffff;                    // (代码 << 16) | 0x3333 带着错误代码结束
        finished = what == 0x5555 || what == 0x7777 || what == 0x3333;
        if (what == 0x3333) exit_code = value >> 16 ? int(value >> 16) : 1;
    }
}

uint32_t Bus::plic_best() const {                                // 优先级最高的；一样高时，号小的优先
    const uint32_t lines = uart_cause() != IIR_NONE ? 1u << UART_SOURCE : 0;
    const uint32_t ready = lines & plic_enable & ~plic_claimed;
    uint32_t best = 0, level = plic_threshold;
    for (uint32_t id = 1; ready >> id != 0 && id < 32; id++)
        if (ready >> id & 1 && plic_prio[id] > level) best = id, level = plic_prio[id];
    return best;
}

void Bus::update_irq() {
    mip = (msip ? MIP_SOFT : 0) | (mtime >= mtimecmp ? MIP_TIMER : 0) | (plic_best() ? MIP_EXT : 0);
}

// ── 16550 串口：发送立刻完成，所以“发送寄存器空”永远成立 ──
uint32_t Bus::uart_cause() const {
    if ((uart_reg[IER] & 1) && !uart_rx.empty()) return IIR_RX;
    return (uart_reg[IER] & 2) && uart_thre ? IIR_THRE : IIR_NONE;
}

uint32_t Bus::uart_read(uint32_t reg) {
    // LCR 最高位是 1 时，0、1 号是波特率分频系数
    if ((uart_reg[LCR] & 0x80) && reg <= IER) return uart_div[reg];
    uint32_t v = uart_reg[reg];
    if (reg == RBR_THR) {
        v = uart_rx.empty() ? 0 : uart_rx.front();
        if (!uart_rx.empty()) uart_rx.pop_front();
    } else if (reg == IIR_FCR) {                                 // 读 IIR：告诉程序中断的原因，顺便清掉“发送空”
        v = uart_cause();
        if (v == IIR_THRE) uart_thre = false;
        if (uart_reg[IIR_FCR] & 1) v |= 0xc0;                    // FIFO 已打开
    } else if (reg == LSR) {
        v = 0x60 | !uart_rx.empty();                             // 位 5、6：可以发；位 0：有输入
    } else if (reg == MSR) {
        v = 0xb0;                                                // 对方在线、可以发
    }
    update_irq();
    return v;
}

void Bus::uart_write(uint32_t reg, uint8_t value) {
    if ((uart_reg[LCR] & 0x80) && reg <= IER) {
        uart_div[reg] = value;
    } else if (reg == RBR_THR) {
        uart_tx.push_back(char(value));
        uart_thre = true;
    } else {
        // 刚打开发送中断：立刻请求一次
        if (reg == IER && (value & ~uart_reg[IER] & 2)) uart_thre = true;
        uart_reg[reg] = value;
    }
}

// ───────────────────────────── 程序的装载 ─────────────────────────────
bool Bus::load_file(const std::string& path, uint32_t addr, uint32_t& entry, std::string& error) {
    std::ifstream f(path, std::ios::binary);
    std::string data((std::istreambuf_iterator<char>(f)), {});
    if (!f) { error = "打不开 " + path; return false; }
    const auto put = [&](uint32_t to, const void* from, size_t n) {
        if (n != 0 && (n > cfg.ram_size || !in_ram(to, uint32_t(n)))) {
            error = path + "：有一段内容放不进 RAM";
            return false;
        }
        if (n != 0) std::memcpy(at(to), from, n);
        return true;
    };
    const auto word = [&](size_t i) {
        uint32_t v = 0;
        if (i + 4 <= data.size()) std::memcpy(&v, &data[i], 4);
        return v;
    };

    if (data.compare(0, 4, "\x7f" "ELF") == 0) {                 // ELF：照程序头，把每一段放到它的物理地址
        if (data[4] != 1 || word(16) >> 16 != 243) {
            error = path + " 不是 32 位 RISC-V 的 ELF";
            return false;
        }
        entry = word(24);
        const uint32_t table = word(28), each = word(40) >> 16, n = word(44) & 0xffff;
        for (uint32_t i = 0; i < n; i++) {
            const uint32_t ph = table + i * each, offset = word(ph + 4), size = word(ph + 16);
            if (word(ph) != 1) continue;                         // 只装 PT_LOAD；没有内容的部分（.bss）本来就是 0
            if (size_t(offset) + size > data.size()) { error = path + " 不完整"; return false; }
            if (!put(word(ph + 12), &data[offset], size)) return false;
        }
        return true;
    }
    const bool hex = path.size() >= 4 && path.compare(path.size() - 4, 4, ".hex") == 0;
    if (!hex) return put(addr, data.data(), data.size());

    // $readmemh：一个数占“位数 / 2”个字节，@ 后面是下标
    std::istringstream lines(data);
    std::string line, token;
    for (uint32_t to = addr, unit = 4; std::getline(lines, line);) {
        std::istringstream tokens(line.substr(0, line.find("//")));
        while (tokens >> token) {
            const bool jump = token[0] == '@';
            const uint64_t v = std::strtoull(&token[jump], nullptr, 16);
            if (jump) { to = addr + unit * uint32_t(v); continue; }
            unit = uint32_t(token.size() + 1) / 2;
            if (unit > 8 || !put(to, &v, unit)) {
                error = path + "：放不进 RAM，或者写法不对：" + token;
                return false;
            }
            to += unit;
        }
    }
    return true;
}

// ───────────────────────────── 配置 ─────────────────────────────
Config Config::small() {
    Config c;
    c.set_isa("rv32i");
    c.ram_base = c.reset_pc = 0;
    c.ram_size = 64 << 10;
    c.ebreak_halts = true;
    return c;
}

bool Config::set_isa(const std::string& isa) {
    if (isa.compare(0, 5, "rv32i") != 0) return false;
    m = a = c = u = zicsr = zifencei = zicntr = false;
    std::istringstream parts(isa.substr(5) + "_");
    std::string letters, name;
    std::getline(parts, letters, '_');
    for (const char ch : letters) {
        bool* const ext = ch == 'm' ? &m : ch == 'a' ? &a : ch == 'c' ? &c
                        : ch == 'u' ? &u : nullptr;
        if (!ext) return false;
        *ext = true;
    }
    while (std::getline(parts, name, '_')) {
        bool* const ext = name == "zicsr" ? &zicsr : name == "zifencei" ? &zifencei
                        : name == "zicntr" ? &zicntr : nullptr;
        if (!ext) return false;
        *ext = true;
    }
    return zicsr || !(u || zicntr);                              // 用户态和计数器都离不开 CSR
}
