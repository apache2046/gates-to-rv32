// desk.cpp —— 坐到机器前面：你的终端变成它的显示器（从 VGA 信号里认出来的，不是偷看内存），你敲的键变成 PS/2 键盘上的按键。
//   desk --flash 文件 [--sd 文件]              Ctrl-A x 退出；Ctrl-A 再按 u d l r a，是按板子上的上、下、左、右、A
// 最下面一行是板子上看得见、听得见的东西：灯、声音，还有机器里过了几秒。仿真比真的慢，慢几倍也写在那里。
#include <cstdarg>
#include <poll.h>
#include <sys/ioctl.h>

#include "eyes.h"
#include "player.h"

namespace {
const char* const SHAPES[32] = {" ", "☺", "☻", "♥", "♦", "●", "♪", "•", "░", "▒", "▓", "█", "█", "▀", "▄", "▌", "▐", "─", "│", "┌", "┐", "└", "┘", "├", "┤", "┬", "┴", "┼", "↑", "↓", "←", "→"};

struct Tty {                                                       // 终端借来用，走的时候还回去
    termios saved{};
    bool raw = false;
    Tty() {
        if (::tcgetattr(0, &saved)) return;
        termios t = saved;
        t.c_lflag &= ~tcflag_t(ICANON | ECHO | ISIG);
        t.c_iflag &= ~tcflag_t(ICRNL | IXON);
        t.c_cc[VMIN] = 1, t.c_cc[VTIME] = 0;
        ::tcsetattr(0, TCSANOW, &t);
        raw = true;
        std::fputs("\x1b[?1049h\x1b[?25l\x1b[2J", stdout);
    }
    ~Tty() {
        if (raw) ::tcsetattr(0, TCSANOW, &saved);
        std::fputs("\x1b[0m\x1b[?25h\x1b[?1049l", stdout);
        std::fflush(stdout);
    }
};
// 不是每个终端软件都认识 24 位的颜色，256 色几乎都认识。它的每种原色有六档：0、95、135、175、215、255，
// 挑离 0、85、170、255 最近的四档，差不到 10，眼睛看不出来
std::string paint(uint8_t ink, uint8_t ground) {
    const auto n = [](uint8_t c) {
        static const int STEP[4] = {0, 1, 3, 5};
        return 16 + 36 * STEP[c >> 4 & 3] + 6 * STEP[c >> 2 & 3] + STEP[c & 3];
    };
    return say("\x1b[38;5;%d;48;5;%dm", n(ink), n(ground));
}
const char* shape(int ch, char* one) {
    if (ch < 0) return "?";
    if (ch < 32) return ch >= 0x0c && ch <= 0x0f ? (const char*[]){"▀", "▄", "▌", "▐"}[ch - 0x0c] : ch >= 0x10 && ch <= 0x1a ? SHAPES[ch + 1] : ch == 0x1b ? "↑" : ch == 0x1c ? "↓" : ch == 0x1d ? "←" : ch == 0x1e ? "→" : ch == 0x1f ? "▚" : SHAPES[ch];
    if (ch == 127) return "□";
    one[0] = char(ch), one[1] = 0;
    return one;
}
}  // namespace

int main(int argc, char** argv) {
    std::string flash, sd;
    for (int i = 1; i + 1 < argc; i += 2) (std::string(argv[i]) == "--sd" ? sd : flash) = argv[i + 1];
    winsize win{};
    const bool tty = ::isatty(1);
    if (tty && ::ioctl(1, TIOCGWINSZ, &win) == 0 && (win.ws_col < 80 || win.ws_row < 28)) {
        std::printf("终端窗口要有 80 列、28 行，现在是 %d 列、%d 行。拉大一点再来\n", win.ws_col, win.ws_row);
        return 2;
    }
    Player p(Player::with(flash, sd));
    Monitor& mon = p.m.monitor;
    const Eyes eyes("computer/rtl/font.hex");
    std::string old[27], esc, button;
    double release = 0, next = 0;
    bool command = false, quit = false;
    const auto t0 = std::chrono::steady_clock::now();
    std::string bye;
    {
        const Tty screen;
        try {
            while (!quit && !p.m.halted()) {
                const auto wall = std::chrono::steady_clock::now();
                p.wait(8);
                // ── 你敲的键 ──
                // 先问有没有，再读。不能把 0 号设成 O_NONBLOCK：在终端里它和 1 号是同一个东西，画面来不及收就会丢掉几行
                unsigned char buf[64];
                pollfd in{0, POLLIN, 0};
                const ssize_t n = ::poll(&in, 1, 0) > 0 ? ::read(0, buf, sizeof buf) : -1;
                if (n == 0) quit = true;                            // 窗口关了，或者输入到头了
                for (ssize_t i = 0; i < n; i++) {
                    const int c = buf[i];
                    if (command) {
                        command = false;
                        static const std::map<int, const char*> KEYS = {{'u', "UP"}, {'d', "DOWN"}, {'l', "LEFT"}, {'r', "RIGHT"}, {'a', "A"}};
                        if (c == 'x' || c == 'q') quit = true;
                        else if (KEYS.count(c)) {
                            if (!button.empty()) p.m.buttons(button, false);
                            p.m.buttons(button = KEYS.at(c), true), release = p.now() + 60;
                        }
                    } else if (!esc.empty()) {
                        esc += char(c);
                        if (esc.size() == 2 && c != '[') p.m.keyboard.type("{esc}"), esc.clear();
                        else if (esc.size() == 3) {
                            static const std::map<int, const char*> ARROWS = {{'A', "{up}"}, {'B', "{down}"}, {'C', "{right}"}, {'D', "{left}"}};
                            if (ARROWS.count(c)) p.m.keyboard.type(ARROWS.at(c));
                            esc.clear();
                        }
                    } else if (c == 1) command = true;
                    else if (c == 27) { esc = "\x1b"; if (i + 1 == n) p.m.keyboard.type("{esc}"), esc.clear(); }
                    else if (c == '\r' || c == '\n') p.m.keyboard.type("\n");
                    else if (c == 127 || c == 8) p.m.keyboard.type("{bs}");
                    else if (c == 9) p.m.keyboard.type("{tab}");
                    else if (c < 27) p.m.keyboard.type(say("{ctrl-%c}", 'a' + c - 1));
                    else if (c >= 32 && c < 127) p.m.keyboard.type(std::string(1, char(c)));
                }
                if (!button.empty() && p.now() >= release) p.m.buttons(button, false), button.clear();
                // ── 画面：哪一行变了就重画哪一行 ──
                if (p.now() < next) continue;
                next = p.now() + 16;
                for (int r = 0; r < 26; r++) {
                    const int y0 = r < 25 ? 40 + 16 * r : 452;              // 第 26 行：状态行，在下边的黑边里
                    std::string line;
                    int was = -1;
                    for (int c = 0; c < 80; c++) {
                        const Eyes::Cell q = eyes.cell(mon.shown, y0, c);
                        if ((q.ink << 8 | q.ground) != was) line += paint(q.ink, q.ground), was = q.ink << 8 | q.ground;
                        char one[2];
                        line += shape(q.ch, one);
                    }
                    if (line != old[r]) std::printf("\x1b[%d;1H%s", r + 1, (old[r] = line).c_str());
                }
                const double slow = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - wall).count() / 8;
                const std::string foot = say(" 变体 %c   灯：%s   声音：%s   机器里过了 %.1f 秒，比真的慢 %.0f 倍   Ctrl-A x 退出", CHIP ? 'C' : 'F', color(p.led()),
                                             p.tone() > 0 ? say("%.0f 赫兹", p.tone()).c_str() : "没有", p.now() / 1000, slow < 1 ? 1 : slow);
                if (foot != old[26]) std::printf("\x1b[0m\x1b[28;1H\x1b[K%s", (old[26] = foot).c_str());
                std::fflush(stdout);
            }
        } catch (const Fault& f) {
            bye = say("机器在 %.3f 毫秒停下：%s\n", p.now(), f.what.c_str());
        }
    }
    const double wall = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::printf("%s机器里过了 %.1f 秒，你等了 %.0f 秒\n", bye.c_str(), p.now() / 1000, wall);
    return bye.empty() ? 0 : 1;
}
