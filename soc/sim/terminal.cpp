// terminal.cpp —— 串口另一头的终端。只碰两根线：看 uart_tx，动 uart_rx，和真的 USB 转串口一样。
// 每一位多长要从 16550 的分频系数算；真的终端得靠人设波特率，这里直接看一眼芯片里的寄存器，省得两边设错。
#include <poll.h>
#include <termios.h>
#include <unistd.h>

#include <cstdio>
#include <cstdlib>
#include <deque>
#include <fstream>

#include "Vsoc_top___024root.h"
#include "model.h"

namespace {
struct Terminal : SimModel {
    Terminal() { active = true; }

    const char* help() const override {
        return "串口\n"
               "  --keys 文字      开机就敲进去的字（\\n 回车，\\e Esc，\\xNN 任意字节）；要等程序准备好就用 --script\n"
               "  --script 文件    照剧本来：“< 文字” 一行是等输出里出现这段文字，“> 文字” 一行是敲进这段文字和回车；写法和 iss 相同\n"
               "  --gap N          两次按键之间隔多少个字符的时间（默认 1）\n"
               "  --expect 文件    结束时把全部输出和这个文件比较，不同就算失败\n"
               "  --quiet-uart     不把输出打印到屏幕\n"
               "                   前两个都没有给，而且在终端里运行：键盘就是串口，先按 Ctrl-A 再按 x 退出\n";
    }

    bool option(const std::string& name, Args& a) override {
        if (name == "--keys") type(unescape(a.next()));
        else if (name == "--script") open_script(a.next());
        else if (name == "--gap") gap = unsigned(number(a.next()));
        else if (name == "--expect") expect = a.next();
        else if (name == "--quiet-uart") quiet = true;
        else return false;
        return scripted = scripted || name == "--keys" || name == "--script", true;
    }

    void start(Vsoc_top& top) override {
        top.uart_rx = 1;
        interactive = !scripted && isatty(STDIN_FILENO) && tcgetattr(STDIN_FILENO, &saved) == 0;
        if (!interactive) return;
        termios raw = saved;                                             // 每个按键立刻送进去，由程序自己回显
        raw.c_lflag &= ~tcflag_t(ICANON | ECHO | ISIG);
        raw.c_iflag &= ~tcflag_t(ICRNL | IXON);
        tcsetattr(STDIN_FILENO, TCSANOW, &raw);
        std::atexit([] { restore(); });
    }

    void before(Vsoc_top& top, uint64_t cycle) override {
        const uint32_t bit = 16 * top.rootp->soc_top__DOT__u_uart__DOT__divisor;
        // ── 发给芯片：起始位、8 个数据位、停止位 ──
        if (tx_left == 0) {
            if (!keys.empty() && bit != 0) tx_frame = 0x200u | uint32_t(keys.front()) << 1, keys.pop_front(), tx_left = 10 + 10 * gap, tx_cnt = 0;
        } else if (++tx_cnt >= bit) {
            tx_cnt = 0, tx_left--;
            tx_frame = tx_frame >> 1 | 0x200u;
        }
        top.uart_rx = tx_left == 0 || (tx_frame & 1);
        if (interactive && (cycle & 0xfff) == 0) keyboard();
    }

    void after(Vsoc_top& top, uint64_t) override {
        // ── 从芯片收：等起始位，在每一位的正中间看一眼 ──
        const uint32_t bit = 16 * top.rootp->soc_top__DOT__u_uart__DOT__divisor;
        if (rx_left == 0) {
            if (last && !top.uart_tx) rx_left = 10, rx_cnt = bit / 2, rx_frame = 0;
        } else if (--rx_cnt == 0) {
            rx_cnt = bit;
            rx_frame = rx_frame >> 1 | uint32_t(top.uart_tx) << 9;
            if (--rx_left == 0) {
                if ((rx_frame & 1) == 0 && rx_frame >> 9) receive(char(rx_frame >> 1));
                else bad_frames++;
            }
        }
        last = top.uart_tx;
    }

    bool finish(Vsoc_top&) override {
        std::fflush(stdout);
        if (!script.empty()) std::printf("剧本：还没有做完，停在 %c %s\n", script.front().first, script.front().second.c_str());
        if (bad_frames) std::printf("终端：有 %u 帧的停止位不对\n", bad_frames);
        if (expect.empty()) return bad_frames == 0;
        std::ifstream f(expect);
        if (!f) die("打不开 " + expect);
        const std::string want((std::istreambuf_iterator<char>(f)), {});
        if (want == all_output) return bad_frames == 0;
        size_t at = 0, line = 1;
        while (at < want.size() && at < all_output.size() && want[at] == all_output[at]) line += want[at++] == '\n';
        std::printf("FAIL  输出和 %s 不同，从第 %zu 行开始：\n  应当是 %s\n  实际是 %s\n", expect.c_str(), line,
                    line_at(want, at).c_str(), line_at(all_output, at).c_str());
        return false;
    }

    std::string all_output;
    void type(const std::string& text) { keys.insert(keys.end(), text.begin(), text.end()); }

private:
    std::deque<uint8_t> keys;
    unsigned gap = 0, tx_left = 0, tx_cnt = 0, tx_frame = 0, rx_left = 0, rx_cnt = 0, rx_frame = 0, bad_frames = 0;
    bool last = true, quiet = false, scripted = false, interactive = false, escape = false;
    std::string expect, seen;
    std::deque<std::pair<char, std::string>> script;
    static termios saved;

    static void restore() { tcsetattr(STDIN_FILENO, TCSANOW, &saved); }

    static std::string line_at(const std::string& s, size_t at) {
        const size_t from = at == 0 ? 0 : s.rfind('\n', at - 1) + 1, to = s.find('\n', from);
        return from >= s.size() ? "（没有了）" : s.substr(from, to == std::string::npos ? to : to - from);
    }

    static std::string unescape(const std::string& s) {
        std::string r;
        for (size_t i = 0; i < s.size(); i++) {
            if (s[i] != '\\' || i + 1 == s.size()) { r += s[i]; continue; }
            const char c = s[++i];
            if (c == 'x' && i + 2 < s.size()) r += char(std::stoi(s.substr(i + 1, 2), nullptr, 16)), i += 2;
            else r += c == 'n' ? '\n' : c == 'r' ? '\r' : c == 't' ? '\t' : c == 'e' ? '\x1b' : c;
        }
        return r;
    }

    void open_script(const std::string& path) {
        std::ifstream f(path);
        if (!f) die("打不开 " + path);
        for (std::string line; std::getline(f, line);)
            if (line.size() > 1 && (line[0] == '<' || line[0] == '>')) script.push_back({line[0], line.substr(2)});
        advance();
    }
    void advance() {                                                     // 剧本往下走：等到了就继续
        for (; !script.empty(); script.pop_front()) {
            const auto& [kind, text] = script.front();
            const size_t at = kind == '<' ? seen.find(text) : 0;
            if (at == std::string::npos) return;
            if (kind == '<') seen.erase(0, at + text.size());
            else type(text + "\n");
        }
    }
    void receive(char c) {
        all_output += c;
        if (!quiet) {
            std::putchar(c);
            if (c == '\n' || interactive) std::fflush(stdout);
        }
        if (!script.empty()) seen += c, advance();
    }
    void keyboard() {
        char ch;
        for (pollfd p{STDIN_FILENO, POLLIN, 0}; poll(&p, 1, 0) > 0 && ::read(STDIN_FILENO, &ch, 1) == 1;) {
            if (escape && ch == 'x') { stop_requested = true; return; }
            escape = ch == 1 && !escape;                                 // Ctrl-A
            if (!escape) type(std::string(1, ch));
        }
    }
} terminal;
termios Terminal::saved;
}  // namespace

void type_text(const std::string& keys) { terminal.type(keys); }
