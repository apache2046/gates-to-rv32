// judge.cpp —— 练习的裁判：坐在机器前面，照每道练习的规格操作，看结果对不对。平常不直接运行它，用 make ex-名字。
//   judge prog   --flash 文件 --words 文件          把一段机器码敲进监控程序，运行，当一个按键的人
//   judge follow --flash 文件 --image 文件 [--short]  把游戏从 USB 线送进去，看灯、听声音、按键，玩几局
//   judge kbd    --flash 文件                      键盘换成你写的接收器，开机，敲两条命令
//   judge card   --flash 文件 --image 文件 --sd 文件  从存储卡装一个程序，运行
//   judge status --flash 文件 [--ref 文件 | --save 文件]  看屏幕下边的状态行
#include <cstdarg>
#include <random>

#include "eyes.h"
#include "player.h"

namespace {
const char CHIPNAME = CHIP ? 'C' : 'F';
std::mt19937 dice(2026);
int between(int a, int b) { return a + int(dice() % unsigned(b - a + 1)); }

// ───────────────────────── prog：反应计时器 ─────────────────────────
void prog(Player& p, const std::string& file) {
    std::ifstream f(file);
    std::vector<std::string> w;
    for (std::string s; f >> s;) w.push_back(s);
    if (w.empty()) throw Wrong{"程序是空的"};
    if (w.size() > 32) throw Wrong{say("程序有 %d 个字，规格里说最多 32 个", int(w.size()))};
    p.boot();
    const double t0 = p.now();
    int lines = 0;
    for (size_t i = 0; i < w.size(); i += 4, lines++) {
        std::string s = say("w %x", 0x80010000u + unsigned(i) * 4);
        for (size_t k = i; k < w.size() && k < i + 4; k++) s += " " + w[k];
        p.type(s + "\n");
        if (!p.hear("> ", 100)) throw Wrong{"敲完一行 w，监控程序没有回来"};
    }
    std::printf("变体 %c：在键盘上敲进去 %d 个字，%d 行，用了 %.2f 秒\n", CHIPNAME, int(w.size()), lines, (p.now() - t0) / 1000);
    for (int n = 1; n <= 3; n++) {
        if (p.led()) throw Wrong{say("还没有运行，%s灯就亮着", color(p.led()))};
        p.m.keyboard.type("g 80010000\n");                         // 不能等敲完再看灯：按下回车函数就开始了，那时键盘还要送“松开回车”
        if (!p.until(200, [&] { return p.led() != 0; }, 8)) throw Wrong{"g 80010000 以后，灯没有亮" + ("\n" + p.screen())};
        const double on = p.now();
        if (p.led() != 2) throw Wrong{say("亮的是%s，应当只有绿灯", color(p.led()))};
        const int react = n == 1 ? 41 : between(60, 260);
        p.wait(react);
        if (p.led() != 2) throw Wrong{say("还没有按键，过了 %d 毫秒灯就变了", react)};
        if (p.m.serial.got.find("= ", p.line) != std::string::npos) throw Wrong{"还没有按键，函数就返回了"};
        p.m.buttons("A", true);
        const double pressed = p.now();
        if (!p.until(3, [&] { return p.led() == 0; })) throw Wrong{"按下 A 以后 3 毫秒，灯还没有灭"};
        p.wait(20);
        p.m.buttons("A", false);
        if (!p.hear("= ", 60) || !p.until(20, [&] { return p.m.serial.got.size() >= p.line + 8; })) throw Wrong{"函数没有返回"};
        const long said = std::strtol(p.m.serial.got.substr(p.line, 8).c_str(), nullptr, 16);
        const double real = pressed - on;
        std::printf("    第 %d 次：灯亮以后 %.1f 毫秒按下 A，程序说 %ld 毫秒\n", n, real, said);
        if (std::fabs(double(said) - real) > 2) throw Wrong{say("误差超过 2 毫秒：应当是 %.0f（十六进制 %x）", real, unsigned(real))};
        if (!p.hear("> ", 60)) throw Wrong{"函数返回了，监控程序却没有回来：是不是改了 s 寄存器或者 sp？"};
    }
    p.type("i\n");
    if (!p.hear("running for", 200)) throw Wrong{"运行过你的程序以后，监控程序不认识命令了"};
}

// ───────────────────────── follow：跟我来 ─────────────────────────
const struct { const char *button, *arrow, *word; int led; double hz; } SIGNAL[4] = {
    {"UP", "{up}", "上", 1, 330}, {"DOWN", "{down}", "下", 2, 440}, {"LEFT", "{left}", "左", 4, 554}, {"RIGHT", "{right}", "右", 7, 659}};

struct Follow {
    Player& p;
    bool arrows;                                                   // 用键盘的方向键，不用板子上的键
    int heard = 0, pressed = 0;

    int watch(double limit, const char* when) {                    // 等一个信号：灯和声音一起来，一起走；返回是哪一个
        if (!p.until(limit, [&] { return p.led() || p.tone() > 0; }, 200)) throw Wrong{say("%s：等了 %.0f 毫秒，没有灯也没有声音", when, limit) + "\n" + p.screen()};
        const double t = p.now();
        p.wait(12);                                                // 声音要听满两个周期才知道是多少赫兹
        const int led = p.led();
        const double hz = p.tone();
        int which = -1;
        for (int i = 0; i < 4; i++)
            if (SIGNAL[i].led == led) which = i;
        if (which < 0) throw Wrong{say("%s：灯的颜色是“%s”，四个信号里没有它", when, color(led))};
        if (std::fabs(hz / SIGNAL[which].hz - 1) > 0.02) throw Wrong{say("%s：灯是“%s”的时候应当配 %.0f 赫兹，听到的是 %.0f", when, color(led), SIGNAL[which].hz, hz)};
        if (!p.until(700, [&] { return !p.led() && !(p.tone() > 0); }, 200)) throw Wrong{say("%s：灯亮了 0.7 秒还不灭，或者声音不停", when)};
        if (p.now() - t < 70) throw Wrong{say("%s：灯只亮了 %.0f 毫秒，人看不清，至少要 80", when, p.now() - t)};
        heard++;
        return which;
    }
    void press(int i) {                                            // 按下，机器应当用同一个信号答应一声
        pressed++;
        if (arrows) p.m.keyboard.type(SIGNAL[i].arrow);
        else p.m.buttons(SIGNAL[i].button, true);
        const int echo = watch(120, "你按键以后");
        if (!arrows) p.m.buttons(SIGNAL[i].button, false);
        if (echo != i) throw Wrong{say("按的是“%s”，机器答应的却是“%s”", SIGNAL[i].word, SIGNAL[echo].word)};
        p.wait(between(25, 60));
    }
    // 从第一轮玩起：好好地玩 rounds 轮，下一轮的第 slip 个故意按错。返回最后看到的次序
    std::vector<int> game(int rounds, int slip) {
        std::vector<int> song;
        for (int n = 1; n <= rounds + 1; n++) {
            std::vector<int> now;
            for (int i = 0; i < n; i++) now.push_back(watch(n == 1 && i == 0 ? 1500 : 900, say("第 %d 轮的第 %d 个信号", n, i + 1).c_str()));
            if (!std::equal(song.begin(), song.end(), now.begin())) throw Wrong{say("第 %d 轮的开头和上一轮不一样，应当只在后面添一个", n)};
            song = now;
            p.wait(between(40, 90));
            if (p.led()) throw Wrong{say("第 %d 轮应当只有 %d 个信号，又来了一个", n, n)};
            for (int i = 0; i < n; i++) {
                const bool wrong = n == rounds + 1 && i + 1 == slip;
                press(wrong ? (song[size_t(i)] + 1) % 4 : song[size_t(i)]);
                if (wrong) break;
            }
        }
        const std::string want = say("score %d", rounds);
        if (!p.see("GAME OVER", 900)) throw Wrong{"按错以后，屏幕上没有出现 GAME OVER"};
        if (!p.see(want, 100)) throw Wrong{"屏幕上应当有“" + want + "”：完整地跟上了几轮\n" + p.screen(25)};
        return song;
    }
};

void follow(Player& p, const std::string& image, bool brief) {
    p.boot();
    p.type("b 9\n");
    if (!p.hear("serial\n?", 200)) throw Wrong{"b 9 没有反应"};
    for (uint8_t b : read_file(image)) p.m.serial.queue.push_back(b);
    if (!p.hear("0 words wrong", 5000)) throw Wrong{"烧进 flash 以后读回来不对"};
    std::printf("变体 %c：从 USB 线收下 %d 个字节，烧成 9 号程序，运行\n", CHIPNAME, int(read_file(image).size()));
    p.type("r 9\n");
    Follow f{p, brief};
    const auto song = f.game(brief ? 2 : 3, brief ? 1 : 2);
    std::string s;
    for (int i : song) s += SIGNAL[i].word;
    std::printf("    用%s玩了一局：最后一轮是“%s”，故意按错一个，它说 GAME OVER\n", brief ? "键盘的方向键" : "板子上的按键", s.c_str());
    if (!brief) {
        std::vector<int> first{song[0]};
        for (int n = 0; n < 5; n++) {
            p.wait(between(5, 180));
            p.press("A", 40);
            first.push_back(f.game(0, 1)[0]);
        }
        s.clear();
        for (int i : first) s += SIGNAL[i].word;
        std::printf("    按 A 又开了五局，六局的第一个信号是“%s”\n", s.c_str());
        if (std::count(first.begin(), first.end(), first[0]) == 6) throw Wrong{"六局的第一个信号都一样：次序不是随机的"};
    }
    std::printf("    看了 %d 个信号，按了 %d 次\n", f.heard, f.pressed);
}

// ───────────────────────── kbd：换上你写的接收器 ─────────────────────────
void kbd(Player& p) {
    p.boot();
    p.type("w 80010000 02a00513 00008067\n");
    p.type("g 80010000\n");
    if (!p.hear("= 0000002a", 100)) throw Wrong{"敲进去两条命令，结果不对。屏幕上是：\n" + p.screen()};
    std::printf("变体 %c：换上你的接收器，开机，在键盘上敲进去一个函数，它返回了 2a\n", CHIPNAME);
}

// ───────────────────────── card：从存储卡装程序 ─────────────────────────
void card(Player& p, const std::string& image) {
    p.boot();
    p.type("b 9\n");
    if (!p.hear("serial\n?", 200)) throw Wrong{"b 9 没有反应"};
    for (uint8_t b : read_file(image)) p.m.serial.queue.push_back(b);
    if (!p.hear("0 words wrong", 6000)) throw Wrong{"烧进 flash 以后读回来不对"};
    p.type("r 9\n");
    if (!p.see("COLORS.IMG", 1500)) throw Wrong{"屏幕上没有列出 COLORS.IMG\n" + p.screen(25)};
    std::printf("变体 %c：屏幕上列出了卡里的文件\n%s", CHIPNAME, p.screen(8).c_str());
    p.type("colors.img\n");
    if (!p.see("16 x 16 colours", 4000)) throw Wrong{"没有运行起来\n" + p.screen(25)};
    std::printf("    敲 colors.img：读出来，运行了。扇区读了 %d 次\n", int(p.m.sd.reads));
}

// ───────────────────────── status：状态行 ─────────────────────────
void status(Player& p, const std::string& ref, const std::string& save) {
    const int TOP = 452;                                           // 画面里的第几条线：上边空 40，字 400，再往下 12
    const Eyes eyes("computer/rtl/font.hex");
    std::vector<uint8_t> shots, want;
    if (!ref.empty()) want = read_file(ref);
    int ground = -1;                                               // 状态行的底色，第一次看见的是什么就一直是什么
    const auto look = [&](bool caps, int second, bool still) {     // still：这时的画面要和原来的机器一样（状态行除外）
        const uint64_t f = p.m.monitor.frames;
        p.until(60, [&] { return p.m.monitor.frames >= f + 2; }, 512);
        if (!save.empty()) { shots.insert(shots.end(), p.m.monitor.shown.begin(), p.m.monitor.shown.end()); return; }
        const std::string got = eyes.row(p.m.monitor.shown, TOP), good = say("  UP 0:00:%02d", second) + (caps ? std::string(61, ' ') + "CAPS" : "");
        std::printf("    %.2f 秒：“%s”\n", p.now() / 1000, got.c_str());
        if (got != good) throw Wrong{"状态行应当是“" + good + "”"};
        const int now = p.m.monitor.shown[size_t(TOP * Monitor::W)];              // 第 0 列是空格，左上角那个点就是底色
        if (ground >= 0 && now != ground) throw Wrong{"字是对的，可是状态行的底色变了：是不是光标的反色漏进来了？这时光标在屏幕的左上角"};
        ground = now;
        const uint8_t* const old = want.data() + shots.size();
        shots.resize(shots.size() + size_t(Monitor::W * Monitor::H));
        for (int y = 0; still && y < Monitor::H; y++)
            for (int x = 0; x < Monitor::W; x++)
                if ((y < TOP || y >= TOP + 16) && p.m.monitor.shown[size_t(y * Monitor::W + x)] != old[y * Monitor::W + x])
                    throw Wrong{say("画面的第 %d 条线第 %d 个点和原来的机器不一样：状态行外面什么也不许动", y, x)};
    };
    p.boot();
    look(false, 0, true);
    p.m.keyboard.type("{caps}");
    p.wait(120);
    look(true, 0, true);
    p.m.keyboard.type("hi{caps}\n");
    p.wait(150);
    look(false, 0, true);
    // 扫到黑边的时候，扫描器停在屏幕左上角那一格上。光标要是也在那里，反色就会漏进状态行，所以要专门把它送过去：
    // 敲进去一小段程序，它发 ESC [ H，然后 0.1 秒不动
    for (const char* s : {"w 80010000 100002b7 01b00513 00a28023 05b00513\n", "w 80010010 00a28023 04800513 00a28023 0200c337\n",
                          "w 80010020 ff832383 00131e37 ff832e83 407e8eb3\n", "w 80010030 ffceece3 00008067\n"}) p.type(s);
    if (p.now() < 1080) p.wait(1080 - p.now());
    p.m.keyboard.type("g 80010000\n");
    p.wait(55);
    look(false, 1, true);
    if (!save.empty()) std::ofstream(save, std::ios::binary).write(reinterpret_cast<const char*>(shots.data()), std::streamsize(shots.size()));
    else std::printf("变体 %c：状态行对了，画面的其余部分和原来的机器一个点也不差\n", CHIPNAME);
}
}  // namespace

int main(int argc, char** argv) {
    std::string flash, sd, words, image, ref, save;
    bool brief = false;
    const std::string task = argc > 1 ? argv[1] : "";
    for (int i = 2; i < argc; i++) {
        const std::string a = argv[i];
        if (a == "--short") { brief = true; continue; }
        if (i + 1 >= argc) return 2;
        const std::string v = argv[++i];
        if (a == "--flash") flash = v;
        else if (a == "--sd") sd = v;
        else if (a == "--words") words = v;
        else if (a == "--image") image = v;
        else if (a == "--ref") ref = v;
        else if (a == "--save") save = v;
        else return 2;
    }
    Player p(Player::with(flash, sd));
    std::setvbuf(stdout, nullptr, _IOLBF, 0);
    try {
        if (task == "prog") prog(p, words);
        else if (task == "follow") follow(p, image, brief);
        else if (task == "kbd") kbd(p);
        else if (task == "card") card(p, image);
        else if (task == "status") status(p, ref, save);
        else return 2;
        if (p.m.serial.bad) throw Wrong{"串口上有坏的字节"};
    } catch (const Wrong& w) {
        std::printf("FAIL  变体 %c，%.1f 毫秒：%s\n", CHIPNAME, p.now(), w.what.c_str());
        return 1;
    } catch (const Fault& f) {
        std::printf("FAIL  变体 %c，%.1f 毫秒，器件不答应：%s\n", CHIPNAME, p.now(), f.what.c_str());
        return 1;
    }
    return 0;
}
