// main.cpp —— 整台小电脑 G1 的仿真：芯片是 Verilator 翻译出来的 g1_chip，其余的器件是 memory.h、people.h 里的模型，
// 按 computer/pins.csv 接在一起。有个剧本在操作它：看屏幕，敲键盘，按键，从 USB 线那头送文件。
#include <chrono>
#include <cmath>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <memory>

#include <poll.h>
#include <termios.h>
#include <unistd.h>

#include "Vg1_chip.h"
#include "Vg1_chip___024root.h"
#include "memory.h"
#include "people.h"
#include "verilated.h"
#ifdef TRACE
#include "verilated_vcd_c.h"
#endif

namespace {
const char* const USAGE = R"(用法：g1 [选项]
  --flash 文件@地址   往 flash 里装一个文件，可以给几次        --sd 文件     插一张存储卡
  --script 文件       照剧本操作（格式见下）                   --shots 目录  剧本里的截图存到哪里（默认 .）
  --files 目录        剧本里 send 的文件在哪里（默认 .）
  --max-ms N          机器里的时间到 N 毫秒还没有完就算失败（默认 5000）
  --tty               你就是 USB 线那头的电脑：键盘接到串口上，Ctrl-A x 退出
  --quiet             不把串口的内容打印出来                   --log 文件    串口的内容另存一份
  --wav 文件          把声音录下来                             --stats       结束时打印跑了多少周期、多少指令
  --seed N            上电时乱成什么样（默认 1）
  --vcd 文件 --from MS --to MS     这一段时间的波形（要用 --trace 编译的版本）
剧本，一行一件事
  < 文字        等串口上出现这段文字（从上次等到的地方往后找）
  ? 文字        等屏幕上出现这段文字：从 VGA 信号里认出来的
  !? 文字       屏幕上现在不许有这段文字
  > 文字        在键盘上敲这一行，再敲回车          >> 文字   同上，不敲回车。{up} {esc} {ctrl-c} 是特别的键
  $ 文字        USB 线那头的电脑送来这一行和回车    send 文件  送来一个文件
  hold A 30     按住一个键 30 毫秒：UP DOWN LEFT RIGHT A
  wait 20       等 20 毫秒                          shot 文件.png  截图
  halt          等程序写关机口                      # 开头的是注释
)";

struct Options {
    std::vector<std::pair<std::string, uint32_t>> flash;
    std::string sd, script, shots = ".", files = ".", log, wav, vcd, font = "computer/rtl/font.hex";
    double max_ms = 5000, from = 0, to = 1e9;
    bool quiet = false, stats = false, tty = false;
    uint32_t seed = 1;
};

double ms(uint64_t cycle) { return double(cycle) / 25000.0; }      // 25 MHz

// ───────────────────────── 剧本 ─────────────────────────
class Script {
public:
    std::vector<std::string> lines;
    size_t at = 0;
    bool wants_halt = false;
    std::string why;                                               // 现在卡在哪一行

    explicit Script(const std::string& path) {
        if (path.empty()) return;
        std::ifstream f(path);
        if (!f) fault("打不开剧本");
        for (std::string s; std::getline(f, s);)
            if (!s.empty() && s[0] != '#') lines.push_back(s);
    }
    bool done() const { return at >= lines.size(); }
};

struct Machine {
    Options o;
    VerilatedContext ctx;
    std::unique_ptr<Vg1_chip> top;
    Flash flash;
    Psram psram;
    SdCard sd;
    Monitor monitor;
    Keyboard keyboard;
    Serial serial;
    Script script;
    uint64_t cycle = 0, retired = 0, qspi_flash = 0, qspi_psram = 0;
    uint64_t wake = 0;                                             // 剧本下次什么时候往前走
    size_t heard = 0, printed = 0;                                 // 串口的内容找到哪里、打印到哪里了
    uint64_t frame_seen = 0;
    bool io_oe_was = false;
    // 声音：板子上一个电阻一个电容，把 PWM 滤成连续的电压
    double speaker = 0, sample_at = 0;
    std::vector<int16_t> wave;

    // 上电时：芯片的触发器和 RAM 里是什么都有可能；FPGA 的触发器一定是 0，RAM 里照样是乱的
    explicit Machine(const Options& opt) : o(opt), monitor(opt.font), script(opt.script) {
        ctx.randReset(CHIP ? 2 : 0);
        ctx.randSeed(int(opt.seed));
        top.reset(new Vg1_chip(&ctx));
#ifndef BACK
        uint32_t x = opt.seed * 2654435761u + 1;
        for (auto& w : top->rootp->g1_chip__DOT__u_soc__DOT__u_ram__DOT__u_mem__DOT__mem.m_storage) x ^= x << 13, x ^= x >> 17, x ^= x << 5, w = x;
#endif
    }

    // 输入引脚：每根线上现在是什么
    void drive() {
        const uint8_t chip_o = uint8_t(top->qspi_io0_o | top->qspi_io1_o << 1 | top->qspi_io2_o << 2 | top->qspi_io3_o << 3);
        const uint8_t chip_oe = uint8_t(top->qspi_io0_oe | top->qspi_io1_oe << 1 | top->qspi_io2_oe << 2 | top->qspi_io3_oe << 3);
        const uint8_t dev_oe = flash.oe | psram.oe, dev = uint8_t((flash.out & flash.oe) | (psram.out & psram.oe));
        if ((chip_oe & dev_oe) || (flash.oe & psram.oe)) fault("QSPI 数据线上有两边同时在驱动");
        const uint8_t bus = uint8_t((chip_o & chip_oe) | (dev & dev_oe) | (0xf & ~chip_oe & ~dev_oe));
        top->qspi_io0_i = bus & 1, top->qspi_io1_i = bus >> 1 & 1, top->qspi_io2_i = bus >> 2 & 1, top->qspi_io3_i = bus >> 3 & 1;
        lines = bus;
    }
    uint8_t lines = 0;
    uint64_t half = 0;                                             // 半个时钟周期的编号

    void edge(bool up) {
        top->clk25_i = up;
        top->eval();
        drive();
        const bool sck = top->qspi_sck_oe ? top->qspi_sck_o : false;
        const bool fcs = top->flash_cs_n_oe ? top->flash_cs_n_o : true, pcs = top->psram_cs_n_oe ? top->psram_cs_n_o : true;
        if (!fcs && !pcs) fault("flash 和 PSRAM 同时被选中");
        half++;
        flash.step(half, fcs, sck, lines);
        psram.step(half, pcs, sck, lines);
        sd.step(top->sd_cs_n_o, top->sd_sck_o, top->sd_mosi_o);
        drive();
        top->sd_miso_i = sd.miso;
    }

    void clock() {
        edge(false);
        edge(true);
        cycle++;
        qspi_flash += !top->flash_cs_n_o;
        qspi_psram += !top->psram_cs_n_o;
        monitor.clock(top->vga_hs_o, top->vga_vs_o,
                      uint8_t(top->vga_r1_o << 5 | top->vga_r0_o << 4 | top->vga_g1_o << 3 | top->vga_g0_o << 2 | top->vga_b1_o << 1 | top->vga_b0_o));
        keyboard.clock();
        serial.clock(top->uart_tx_o);
        top->ps2_clk_i = keyboard.clk && !top->ps2_clk_oe;
        top->ps2_dat_i = keyboard.dat && !top->ps2_dat_oe;
        top->uart_rx_i = serial.to_chip;
        // 扩展口空着：自己推的，自己读得到；没有人推的，这里当作 0
        top->ext0_i = top->ext0_oe && top->ext0_o, top->ext1_i = top->ext1_oe && top->ext1_o, top->ext2_i = top->ext2_oe && top->ext2_o;
        top->ext3_i = top->ext3_oe && top->ext3_o, top->ext4_i = top->ext4_oe && top->ext4_o, top->ext5_i = top->ext5_oe && top->ext5_o;
#ifndef BACK                                                       // 从位流读回来的网表里，里面的名字都没有了
        // 变体 F 的处理器时钟慢一半：一条指令的退休标志会亮两个周期，只数一次
        retired += top->rootp->g1_chip__DOT__u_soc__DOT__retired && (chip() || (cycle & 1));
#endif
        if (!o.wav.empty()) {
            speaker += ((top->audio_o ? 1.0 : 0.0) - speaker) * (1.0 / (25e6 * 8e-6));      // RC = 8 微秒：20 kHz 以上的慢慢滤掉
            sample_at += 48000.0 / 25e6;
            if (sample_at >= 1) sample_at -= 1, wave.push_back(int16_t(speaker * 20000));
        }
    }
    bool chip() const { return CHIP; }
#ifndef BACK
    bool halted() const { return top->rootp->g1_chip__DOT__u_soc__DOT__halt && !top->rootp->g1_chip__DOT__u_soc__DOT__reboot; }
#else
    bool halted() const { return false; }
#endif

    static bool begins(const std::string& s, const char* p) { return s.rfind(p, 0) == 0; }
    void buttons(const std::string& name, bool down) {
        if (name == "UP") top->btn_up_n_i = !down;
        else if (name == "DOWN") top->btn_down_n_i = !down;
        else if (name == "LEFT") top->btn_left_n_i = !down;
        else if (name == "RIGHT") top->btn_right_n_i = !down;
        else if (name == "A") top->btn_a_n_i = !down;
        else fault("剧本：没有这个按键");
    }
    std::string pressed;

    // 每隔一会儿看一次：这一行的条件满足了没有，满足了就做下一行
    void play() {
        while (!script.done()) {
            const std::string& s = script.lines[script.at];
            script.why = s;
            if (begins(s, "< ")) {
                const size_t k = serial.got.find(s.substr(2), heard);
                if (k == std::string::npos) return;
                heard = k + s.size() - 2;
            } else if (begins(s, "? ")) {
                if (looked == monitor.frames + 1) return;          // 这幅画面已经认过了，等下一幅
                looked = monitor.frames + 1;
                if (monitor.text().find(s.substr(2)) == std::string::npos) return;
                looked = 0;
            } else if (begins(s, "!? ")) {
                if (monitor.text().find(s.substr(3)) != std::string::npos) fault("屏幕上出现了不该有的文字");
            } else if (begins(s, ">> ")) keyboard.type(s.substr(3));
            else if (s == ">" || begins(s, "> ")) keyboard.type((s.size() > 2 ? s.substr(2) : "") + "\n");
            else if (begins(s, "$ ")) {
                for (char c : s.substr(2) + "\r") serial.queue.push_back(uint8_t(c));
            } else if (begins(s, "send ")) {
                for (uint8_t b : read_file(o.files + "/" + s.substr(5))) serial.queue.push_back(b);
            } else if (begins(s, "wait ") || begins(s, "hold ")) {
                if (begins(s, "hold ") && pressed.empty()) {
                    char name[16] = "";
                    double t = 0;
                    std::sscanf(s.c_str(), "hold %15s %lf", name, &t);
                    buttons(pressed = name, true);
                    wake = cycle + uint64_t(t * 25000);
                    return;
                }
                if (!pressed.empty()) buttons(pressed, false), pressed.clear();
                else if (!waited) { waited = true; wake = cycle + uint64_t(std::atof(s.c_str() + 5) * 25000); return; }
                waited = false;
            } else if (begins(s, "shot ")) {
                if (!waited) { waited = true; frame_seen = monitor.frames; }
                if (monitor.frames < frame_seen + 2) return;       // 等一幅从头到尾都是现在的画面
                waited = false;
                const std::string path = o.shots + "/" + s.substr(5);
                if (!monitor.save(path)) fault("截图写不进去");
                std::fprintf(stderr, "[%.1f 毫秒：截图 %s]\n", ms(cycle), path.c_str());
            } else if (s == "halt") {
                if (!halted()) return;
            } else fault("剧本：看不懂这一行");
            script.at++;
        }
    }
    bool waited = false;
    uint64_t looked = 0;

    // --tty：标准输入来的字节送上串口线。Ctrl-A 是仿真程序自己的命令键，和 soc/ 的仿真程序一样，连按两个才是一个 Ctrl-A
    bool quit = false, command = false;
    void listen() {
        // 先问有没有，再读。不能把 0 号设成 O_NONBLOCK：在终端里它和 1 号是同一个东西，字来不及印就会丢，退出以后还留在你的终端上
        pollfd in{0, POLLIN, 0};
        uint8_t buf[256];
        const ssize_t n = ::poll(&in, 1, 0) > 0 ? ::read(0, buf, sizeof buf) : 0;
        for (ssize_t i = 0; i < n; i++) {
            if (!command && buf[i] == 1) command = true;
            else {
                if (command && (buf[i] == 'x' || buf[i] == 'q')) quit = true;
                else serial.queue.push_back(buf[i]);
                command = false;
            }
        }
    }

    void print() {
        if (!o.quiet) std::fwrite(serial.got.data() + printed, 1, serial.got.size() - printed, stdout), std::fflush(stdout);
        printed = serial.got.size();
    }
};

void save_wav(const std::string& path, const std::vector<int16_t>& w) {
    FILE* const f = std::fopen(path.c_str(), "wb");
    if (!f) return;
    const auto u32 = [&](uint32_t v) { std::fwrite(&v, 4, 1, f); };
    const auto u16 = [&](uint16_t v) { std::fwrite(&v, 2, 1, f); };
    const uint32_t n = uint32_t(w.size() * 2);
    std::fwrite("RIFF", 1, 4, f), u32(36 + n), std::fwrite("WAVEfmt ", 1, 8, f), u32(16), u16(1), u16(1), u32(48000), u32(96000), u16(2), u16(16);
    std::fwrite("data", 1, 4, f), u32(n), std::fwrite(w.data(), 2, w.size(), f);
    std::fclose(f);
}
}  // namespace

int main(int argc, char** argv) {
    Options o;
    for (int i = 1; i < argc; i++) {
        const std::string a = argv[i];
        const auto next = [&]() -> std::string {
            if (i + 1 >= argc) { std::fprintf(stderr, "%s 后面缺东西\n", a.c_str()); std::exit(2); }
            return argv[++i];
        };
        if (a == "--flash") {
            const std::string v = next();
            const size_t k = v.rfind('@');
            o.flash.push_back({v.substr(0, k), k == std::string::npos ? 0u : uint32_t(std::strtoul(v.c_str() + k + 1, nullptr, 0))});
        } else if (a == "--sd") o.sd = next();
        else if (a == "--script") o.script = next();
        else if (a == "--shots") o.shots = next();
        else if (a == "--files") o.files = next();
        else if (a == "--max-ms") o.max_ms = std::atof(next().c_str());
        else if (a == "--log") o.log = next();
        else if (a == "--wav") o.wav = next();
        else if (a == "--vcd") o.vcd = next();
        else if (a == "--from") o.from = std::atof(next().c_str());
        else if (a == "--to") o.to = std::atof(next().c_str());
        else if (a == "--font") o.font = next();
        else if (a == "--seed") o.seed = uint32_t(std::atoi(next().c_str()));
        else if (a == "--tty") o.tty = true;
        else if (a == "--quiet") o.quiet = true;
        else if (a == "--stats") o.stats = true;
        else { std::fputs(USAGE, a == "--help" ? stdout : stderr); return a == "--help" ? 0 : 2; }
    }

    termios saved{};
    if (o.tty) {
        o.max_ms = 1e12;
        if (::tcgetattr(0, &saved) == 0) {
            termios raw = saved;
            raw.c_lflag &= ~tcflag_t(ICANON | ECHO | ISIG);
            raw.c_iflag &= ~tcflag_t(ICRNL | IXON);
            ::tcsetattr(0, TCSANOW, &raw);
        }
    }
    int code = 0;
    std::unique_ptr<Machine> m;
    const auto t0 = std::chrono::steady_clock::now();
    try {
        m.reset(new Machine(o));
        for (const auto& [file, at] : o.flash) {
            const auto d = read_file(file);
            if (at + d.size() > m->flash.mem.size()) fault("flash 装不下");
            std::copy(d.begin(), d.end(), m->flash.mem.begin() + at);
        }
        if (!o.sd.empty()) m->sd.mem = read_file(o.sd);
        auto* const top = m->top.get();
#ifdef TRACE
        VerilatedVcdC tracer;
        if (!o.vcd.empty()) m->ctx.traceEverOn(true), top->trace(&tracer, 99), tracer.open(o.vcd.c_str());
#endif
        // 上电：键都松着，线都被电阻拉高，RST_N 被板子上的电容拉低一会儿
        top->btn_up_n_i = top->btn_down_n_i = top->btn_left_n_i = top->btn_right_n_i = top->btn_a_n_i = 1;
        top->uart_rx_i = top->ps2_clk_i = top->ps2_dat_i = top->sd_miso_i = 1;
        top->ext0_i = top->ext1_i = top->ext2_i = top->ext3_i = top->ext4_i = top->ext5_i = 0;
        top->rst_n_i = 0;
        const uint64_t limit = uint64_t(o.max_ms * 25000);
        while (true) {
            if (m->cycle == 100) top->rst_n_i = 1;
            m->clock();
#ifdef TRACE
            if (!o.vcd.empty() && ms(m->cycle) >= o.from && ms(m->cycle) < o.to) tracer.dump(m->cycle * 40);
#endif
            if (m->cycle % 512 == 0 && m->cycle >= m->wake) {
                m->print();
                if (o.tty) m->listen();
                m->play();
                if (!o.script.empty() && m->script.done() && m->keyboard.idle()) break;
                if (o.script.empty() && (m->halted() || m->quit)) break;
            }
            if (m->cycle >= limit) {
                m->print();
                std::fprintf(stderr, "\nFAIL  到了 %.0f 毫秒还没有完%s%s\n屏幕上是：\n%s", o.max_ms,
                             o.script.empty() ? "" : "，剧本停在：", m->script.why.c_str(), m->monitor.text().c_str());
                code = 1;
                break;
            }
        }
        m->print();
    } catch (const Fault& f) {
        if (m) m->print();
        std::fprintf(stderr, "\nFAIL  %.3f 毫秒：%s%s%s\n", m ? ms(m->cycle) : 0, f.what.c_str(),
                     m && !m->script.why.empty() ? "；剧本在：" : "", m ? m->script.why.c_str() : "");
        code = 1;
    }
    if (o.tty) ::tcsetattr(0, TCSANOW, &saved);
    if (!m) return 2;
    if (m->serial.bad) std::fprintf(stderr, "FAIL  串口上有 %llu 个字节的停止位不对\n", (unsigned long long)m->serial.bad), code = 1;
    if (!o.log.empty()) std::ofstream(o.log, std::ios::binary) << m->serial.got;
    if (!o.wav.empty()) save_wav(o.wav, m->wave);
    if (!code) std::fprintf(stderr, "\nPASS  变体 %c，%.1f 毫秒\n", CHIP ? 'C' : 'F', ms(m->cycle));
    if (o.stats) {
        const double s = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count(), clocks = double(m->cycle) / (CHIP ? 1 : 2);
        if (m->retired) std::fprintf(stderr, "处理器 %.0f 个周期，%llu 条指令，CPI %.2f；", clocks, (unsigned long long)m->retired, clocks / double(m->retired));
        std::fprintf(stderr, "flash 选中 %.1f%%，PSRAM 选中 %.1f%% 的时间，PSRAM 片选最长低 %.2f 微秒\n",
                     100.0 * double(m->qspi_flash) / double(m->cycle), 100.0 * double(m->qspi_psram) / double(m->cycle), double(m->psram.longest) * 0.02);
        std::fprintf(stderr, "仿真用了 %.1f 秒，每秒 %.2f 百万个 25 MHz 的周期\n", s, double(m->cycle) / s / 1e6);
    }
    return code;
}
