// flash.cpp —— 接在 SPI 片选 0 上的一片 16 MiB 的 NOR flash，命令和 W25Q128 一类的芯片相同。只碰四根引脚。
//   9f JEDEC ID   03 READ   0b FAST READ   05 读状态   06 允许写   02 写一页（最多 256 个字节）   20 擦一个 4 KiB 的扇区
// 擦过的地方全是 ff；写只能把 1 变成 0，所以改写之前要先擦。写和擦都要等，这期间只认 05。
#include <cstdio>
#include <fstream>

#include "model.h"

namespace {
struct Flash : SimModel {
    const char* help() const override {
        return "SPI flash（硬件要带 HAS_SPI=1）\n"
               "  --flash 文件     装进 flash 的内容；写成 文件@地址 可以放到别处，可以给好几次。没有装的地方是 ff\n"
               "  --flash-out 文件 结束时把前 1 MiB 存下来，看程序写进了什么\n"
               "  --flash-log      每条命令打印一行\n";
    }
    bool option(const std::string& name, Args& a) override {
        if (name == "--flash") load(a.next());
        else if (name == "--flash-out") save = a.next();
        else if (name == "--flash-log") log = true;
        else return false;
        return active = true;
    }

    // 引脚在时钟沿之后变；这里看到变化，下一个周期 miso 才换好，相当于芯片的输出延迟
    void before(Vsoc_top& top, uint64_t) override { top.spi_miso = bit; }
    void after(Vsoc_top& top, uint64_t cycle) override {
        const bool cs = !(top.spi_cs_n & 1), rise = top.spi_sck && !sck, fall = !top.spi_sck && sck;
        if (cs && !was_cs) {
            if (cycle - released < 3) complain(cycle, "片选太短，上一条命令还没有结束");
            n = 0, op = 0, addr = 0;
        }
        if (cs && rise) {
            if (top.spi_mosi != mosi) complain(cycle, "SCK 升起来的同时 mosi 在变");
            shift = uint8_t(shift << 1 | top.spi_mosi);
            if (++n % 8 == 0) byte(cycle, shift, n / 8);
        }
        if (cs && fall && n >= 8) bit = out >> (7 - n % 8) & 1;
        if (!cs && was_cs) released = cycle, bit = 1, finish_command(cycle);
        sck = top.spi_sck, mosi = top.spi_mosi, was_cs = cs;
    }
    bool finish(Vsoc_top&) override {
        if (!save.empty()) std::ofstream(save, std::ios::binary).write(reinterpret_cast<const char*>(mem.data()), 1 << 20);
        if (errors) std::printf("flash：%u 处时序错误\n", errors);
        return errors == 0;
    }

private:
    std::vector<uint8_t> mem = std::vector<uint8_t>(16 << 20, 0xff);
    std::string save;
    std::vector<uint8_t> page;
    bool sck = false, mosi = false, was_cs = false, bit = true, wel = false, log = false;
    uint8_t shift = 0, op = 0, out = 0xff;
    unsigned n = 0, errors = 0;
    uint32_t addr = 0;
    uint64_t released = 0, busy_until = 0;

    void complain(uint64_t cycle, const char* what) {
        if (errors++ < 5) std::printf("flash：第 %llu 个周期，%s\n", (unsigned long long)cycle, what);
    }
    void load(const std::string& item) {
        const size_t at = item.rfind('@');
        std::ifstream f(item.substr(0, at), std::ios::binary);
        if (!f) die("打不开 " + item.substr(0, at));
        const uint64_t base = at == std::string::npos ? 0 : number(item.substr(at + 1));
        const std::string data((std::istreambuf_iterator<char>(f)), {});
        if (base + data.size() > mem.size()) die(item + " 放不进 16 MiB 的 flash");
        std::copy(data.begin(), data.end(), mem.begin() + long(base));
    }

    // 第 k 个字节刚收完。准备好接下来要送出去的那个字节
    void byte(uint64_t cycle, uint8_t v, unsigned k) {
        const bool busy = cycle < busy_until;
        out = 0xff;
        if (k == 1) {
            op = v;
            if (busy && op != 0x05) complain(cycle, "还在写或者擦，就来了别的命令"), op = 0;
        } else if (k <= 4) addr = (addr << 8 | v) & 0xffffff;
        const unsigned skip = op == 0x0b ? 5 : 4;                        // 数据从第几个字节之后开始
        if (op == 0x9f) out = k <= 3 ? "\xef\x40\x18"[k - 1] : 0xff;
        else if (op == 0x05) out = uint8_t((busy ? 1 : 0) | (wel ? 2 : 0));
        else if ((op == 0x03 || op == 0x0b) && k >= skip) out = mem[(addr + k - skip) & 0xffffff];
        else if (op == 0x02 && k > 4) page.push_back(v);
        else if (op != 0x9f && op != 0x05 && op != 0x03 && op != 0x0b && op != 0x02 && op != 0x20 && op != 0x06 && op != 0 && k == 1)
            std::printf("flash：不认识的命令 %02x\n", op);
    }
    void finish_command(uint64_t cycle) {                                // 片选放开：写和擦这时才真的开始
        if (log && n >= 8) std::printf("flash：%02x 地址 %06x，一共 %u 个字节\n", op, addr & 0xffffff, n / 8);
        if (op == 0x06) wel = true;
        if ((op == 0x02 || op == 0x20) && !wel) complain(cycle, "没有先发 06，写和擦都不起作用");
        else if (op == 0x02) {                                           // 到了一页的末尾，从这一页的开头接着写
            for (size_t i = 0; i < page.size(); i++) mem[(addr & 0xffff00) | ((addr + i) & 0xff)] &= page[i];
            wel = false, busy_until = cycle + 20000;                     // 50 MHz 下 0.4 ms
        } else if (op == 0x20) {
            std::fill_n(mem.begin() + long(addr & 0xfff000), 4096, uint8_t(0xff));
            wel = false, busy_until = cycle + 200000;                    // 真的芯片要几十毫秒，这里缩短成 4 ms
        }
        page.clear();
    }
} flash;
}  // namespace
