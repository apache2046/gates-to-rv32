// desk.cpp —— 桌上一块焊好的 G1，一台显示器，一根 USB 线，和一个照着屏幕做的人。
// 芯片是 Verilator 翻译出来的 g1_chip，存储器、显示器、串口是 computer/sim 里的模型。谁和谁连着，不写在这里：
// 从 wires.txt 读，那是 selftest.py 照 KiCad 的网表和一处毛病算出来的。一根线（节点）上可以有几个人说话：
// 都推高是 1，有人拉低就是 0（拉低的晶体管比推高的有力气），没有人说话听上拉电阻的，连电阻也没有就保持原样。
#include <algorithm>
#include <fstream>
#include <functional>
#include <memory>

#include "Vg1_chip.h"
#include "memory.h"
#include "people.h"
#include "verilated.h"

namespace {
enum { FREE, UP, LOW, HIGH };                                      // 节点自己的脾气：没有，有上拉，接着地，接着电源

struct Out { const uint8_t *o, *oe; int node; };                   // 芯片往外送的一根：oe 是空的就一直在送；o 是空的就是开漏
struct In { uint8_t* i; int node; };

struct Desk {
    VerilatedContext ctx;
    std::unique_ptr<Vg1_chip> top;
    Flash flash;
    Psram psram;
    SdCard card;
    Monitor monitor;
    Serial serial;
    std::vector<uint8_t> kind, level, lo, hi;
    std::vector<Out> outs;
    std::vector<In> ins;
    std::map<std::string, int> at;                                 // 别的器件的脚 -> 节点；没有写的就是没有接上
    int f[9], p[9], c[9], vga[8];                                  // flash、PSRAM、存储卡的 1 – 8 号脚；行场同步和六根颜色线
    int say = -1, hear = -1, sound = -1, held = -1;
    uint64_t cycle = 0, fights = 0, half = 0, beeps = 0;
    bool ticking = true, sound_was = false;
    std::string complaint;                                         // 存储器第一次听见怪话，说了什么

    Desk(const std::string& wires, const std::string& font) : monitor(font) {
        ctx.randReset(0);
        top.reset(new Vg1_chip(&ctx));
        std::ifstream file(wires);
        std::string word, name;
        for (int n; file >> word;) {
            if (word == "nodes") { file >> n; kind.assign(size_t(n), FREE); level.assign(size_t(n), 1); lo = hi = level; }
            else if (word == "kind") { std::string k; file >> n >> k; kind[size_t(n)] = k == "up" ? UP : k == "low" ? LOW : HIGH; }
            else { file >> name >> n; at[word + "." + name] = n; }
        }
        auto* const t = top.get();
        const auto out = [&](const char* net, const uint8_t* o, const uint8_t* oe) { if (at.count(std::string("chip.") + net)) outs.push_back({o, oe, at[std::string("chip.") + net]}); };
        const auto in = [&](const char* net, uint8_t* i) { ins.push_back({i, node(std::string("chip.") + net)}); };
        out("QSPI_SCK", &t->qspi_sck_o, &t->qspi_sck_oe), out("FLASH_CS_N", &t->flash_cs_n_o, &t->flash_cs_n_oe), out("PSRAM_CS_N", &t->psram_cs_n_o, &t->psram_cs_n_oe);
        out("QSPI_IO0", &t->qspi_io0_o, &t->qspi_io0_oe), out("QSPI_IO1", &t->qspi_io1_o, &t->qspi_io1_oe);
        out("QSPI_IO2", &t->qspi_io2_o, &t->qspi_io2_oe), out("QSPI_IO3", &t->qspi_io3_o, &t->qspi_io3_oe);
        out("EXT0", &t->ext0_o, &t->ext0_oe), out("EXT1", &t->ext1_o, &t->ext1_oe), out("EXT2", &t->ext2_o, &t->ext2_oe);
        out("EXT3", &t->ext3_o, &t->ext3_oe), out("EXT4", &t->ext4_o, &t->ext4_oe), out("EXT5", &t->ext5_o, &t->ext5_oe);
        out("UART_TX", &t->uart_tx_o, nullptr), out("AUDIO", &t->audio_o, nullptr), out("VGA_HS", &t->vga_hs_o, nullptr), out("VGA_VS", &t->vga_vs_o, nullptr);
        out("VGA_R1", &t->vga_r1_o, nullptr), out("VGA_R0", &t->vga_r0_o, nullptr), out("VGA_G1", &t->vga_g1_o, nullptr), out("VGA_G0", &t->vga_g0_o, nullptr);
        out("VGA_B1", &t->vga_b1_o, nullptr), out("VGA_B0", &t->vga_b0_o, nullptr);
        out("SD_CS_N", &t->sd_cs_n_o, nullptr), out("SD_SCK", &t->sd_sck_o, nullptr), out("SD_MOSI", &t->sd_mosi_o, nullptr);
        out("LED_R_N", nullptr, &t->led_r_n_oe), out("LED_G_N", nullptr, &t->led_g_n_oe), out("LED_B_N", nullptr, &t->led_b_n_oe);
        in("QSPI_IO0", &t->qspi_io0_i), in("QSPI_IO1", &t->qspi_io1_i), in("QSPI_IO2", &t->qspi_io2_i), in("QSPI_IO3", &t->qspi_io3_i);
        in("EXT0", &t->ext0_i), in("EXT1", &t->ext1_i), in("EXT2", &t->ext2_i), in("EXT3", &t->ext3_i), in("EXT4", &t->ext4_i), in("EXT5", &t->ext5_i);
        in("UART_RX", &t->uart_rx_i), in("SD_MISO", &t->sd_miso_i);
        in("BTN_UP_N", &t->btn_up_n_i), in("BTN_DOWN_N", &t->btn_down_n_i), in("BTN_LEFT_N", &t->btn_left_n_i), in("BTN_RIGHT_N", &t->btn_right_n_i), in("BTN_A_N", &t->btn_a_n_i);
        t->ps2_clk_i = t->ps2_dat_i = 1, t->rst_n_i = 1;
        for (int k = 1; k <= 8; k++) f[k] = node("U2." + std::to_string(k)), p[k] = node("U3." + std::to_string(k)), c[k] = node("J4." + std::to_string(k));
        if (c[2] >= 0) card.mem.assign(32768, 0);                  // 插着一张空白的卡
        const char* const V[8] = {"hs", "vs", "r1", "r0", "g1", "g0", "b1", "b0"};
        for (int k = 0; k < 8; k++) vga[k] = node(std::string("vga.") + V[k]);
        say = node("usb.hears"), hear = node("usb.says"), sound = node("ear.sound");
        ticking = node("chip.CLK25") >= 0 && node("clock.runs") >= 0;
    }
    int node(const std::string& name) const { const auto i = at.find(name); return i == at.end() ? -1 : i->second; }
    bool see(int n, bool idle = true) const { return n < 0 ? idle : level[size_t(n)]; }
    uint8_t nibble(const int* d) const { return uint8_t(see(d[5]) | see(d[2]) << 1 | see(d[3]) << 2 | see(d[7]) << 3); }

    void speak(int n, bool bit) { if (n >= 0) (bit ? hi : lo)[size_t(n)] = 1; }
    void four(const int* d, uint8_t out, uint8_t oe) {
        const int pin[4] = {d[5], d[2], d[3], d[7]};
        for (int k = 0; k < 4; k++) if (oe >> k & 1) speak(pin[k], out >> k & 1);
    }
    void resolve(bool count) {
        std::fill(lo.begin(), lo.end(), 0), std::fill(hi.begin(), hi.end(), 0);
        for (const Out& w : outs) if (!w.oe || *w.oe) speak(w.node, w.o && *w.o);
        four(f, flash.out, flash.oe), four(p, psram.out, psram.oe);
        if (c[2] >= 0 && !see(c[2])) speak(c[7], card.miso);       // 没有选中的卡松手
        speak(hear, serial.to_chip);
        speak(held, false);
        for (size_t n = 0; n < kind.size(); n++) {
            fights += count && (lo[n] || kind[n] == LOW) && hi[n];
            level[n] = kind[n] == LOW ? 0 : kind[n] == HIGH ? 1 : lo[n] ? 0 : hi[n] || kind[n] == UP ? 1 : level[n];
        }
        for (const In& w : ins) *w.i = see(w.node);
    }
    void note(const std::function<void()>& what) {                 // 模型听见不合规矩的话会报错；真的器件只是不理会
        try { what(); } catch (const Fault& e) { if (complaint.empty()) complaint = e.what; }
    }
    void edge(bool up) {
        top->clk25_i = up;
        top->eval();
        resolve(false);
        half++;
        note([&] { flash.step(half, see(f[1]), see(f[6], false), nibble(f)); });
        note([&] { psram.step(half, see(p[1]), see(p[6], false), nibble(p)); });
        note([&] { card.step(see(c[2]), see(c[5], false), see(c[3])); });
        resolve(up);
    }
    void clock() {
        edge(false), edge(true);
        cycle++;
        uint8_t rgb = 0;
        for (int k = 2; k < 8; k++) rgb = uint8_t(rgb << 1 | see(vga[k], false));
        note([&] { monitor.clock(see(vga[0], false), see(vga[1], false), rgb); });
        serial.clock(see(say));
        const bool s = see(sound, false);
        beeps += s != sound_was, sound_was = s;
    }
};

// 串口上的字，去掉改颜色的控制码
std::string plain(const std::string& s) {
    std::string out;
    for (size_t i = 0; i < s.size(); i++) {
        if (s[i] == 27) { while (i < s.size() && !std::isalpha(uint8_t(s[i]))) i++; }
        else if (s[i] != '\r') out += s[i];
    }
    return out;
}

struct Step { const char *prompt, *name, *key; int lamps; };
const Step STEPS[5] = {{"red? press UP", "red", "UP", 4}, {"green? press DOWN", "green", "DOWN", 2}, {"blue? press LEFT", "blue", "LEFT", 1},
                       {"all three? press RIGHT", "all three", "RIGHT", 7}, {"sound? press A", "sound", "A", 0}};
}  // namespace

int main(int argc, char** argv) {
    if (argc != 4) return std::fprintf(stderr, "用法：desk 接线.txt 程序.img 字库.hex\n"), 2;
    Desk d(argv[1], argv[3]);
    const auto image = read_file(argv[2]);
    std::copy(image.begin(), image.end(), d.flash.mem.begin() + 0x100000);
    const auto run = [&](double ms) { for (uint64_t n = uint64_t(ms * 25000); n--;) d.clock(); };
    const auto text = [&] { const std::string s = plain(d.serial.got); return s.size() > 3 ? s : d.monitor.text(); };      // 控制台没有声音，就看屏幕
    const auto wait = [&](const std::string& what, double ms) {
        for (double t = 0; t < ms; t += 2) { if (text().find(what) != std::string::npos) return true; run(2); }
        return false;
    };
    const auto patience = [&] { return plain(d.serial.got).size() > 3 ? 12.0 : 60.0; };         // 屏幕 16 毫秒才换一幅
    const auto lamp = [&](const char* c) { const int n = d.node(std::string("led.") + c); return n >= 0 && !d.level[size_t(n)]; };
    std::string seen;
    if (d.ticking) {
        run(30);
        for (const Step& s : STEPS) {
            if (!wait(s.prompt, s.lamps == 4 ? 60 : 3 * patience())) break;
            d.beeps = 0;
            run(2);
            const int lit = lamp("r") << 2 | lamp("g") << 1 | lamp("b");
            const bool right = s.lamps ? lit == s.lamps : d.beeps > 1;
            if (!right) seen += s.lamps ? std::string(" ") + (s.lamps == 7 ? "three" : s.name) + "=" + (lit & 4 ? "r" : "") + (lit & 2 ? "g" : "") + (lit & 1 ? "b" : "") + (lit ? "" : "dark") : " sound=quiet";
            if (right) d.held = d.node(std::string("key.") + s.key), run(4), d.held = -1, run(4);
            if (!wait(std::string(s.key) + ": ", right ? patience() : 0)) {            // 灯不对，或者按了没有反应：在键盘上按一下，跳过
                if (right) seen += std::string(" ") + s.key + "=stuck";
                d.serial.queue.push_back(' ');
                wait(std::string(s.key) + ": ", patience());
            }
        }
        wait("of 9 ok", 60);
        run(34);                                                   // 再等两幅画面，看清楚屏幕
    }
    const std::string all = text(), console = plain(d.serial.got), screen = d.monitor.text();
    if (all.find("of 9 ok") != std::string::npos) {                // 最后一句是“Press a key”：在电脑上敲一下，它应当重新开机，再报一次名字
        const auto names = [&] { size_t n = 0; const std::string s = text(); for (size_t k = 0; (k = s.find("G1F", k)) != std::string::npos; k++) n++; return n; };
        const size_t before = names();
        d.serial.queue.push_back(' ');
        for (int k = 0; k < 30 && names() == before; k++) run(2);
        if (names() == before) seen += " console=deaf";
    }
    std::printf("ticking %d\nms %.1f\nfights %llu\nconsole %zu\nscreen %d\n", d.ticking, double(d.cycle) / 25000, (unsigned long long)d.fights, console.size(),
                screen.find("press") != std::string::npos || screen.find("G1") != std::string::npos);
    std::printf("seen%s\ncomplaint %s\n", seen.c_str(), d.complaint.c_str());
    for (const Step& s : STEPS) {                                  // 屏幕上这个词是什么颜色：找一个和底色不一样的点
        const size_t at = screen.find(s.prompt);
        if (at == std::string::npos) continue;
        const auto row = size_t(std::count(screen.begin(), screen.begin() + long(at), '\n')), col = at - (screen.rfind('\n', at) + 1);
        const uint8_t* const p = &d.monitor.shown[(40 + row * 16) * 640 + col * 8];
        for (int y = 0; y < 16; y++) for (int x = 0; x < 8; x++) if (p[y * 640 + x] != p[0]) { std::printf("color %d %s\n", p[y * 640 + x], s.name); y = 16; break; }
    }
    std::printf("text\n%s", all.c_str());
    return 0;
}
