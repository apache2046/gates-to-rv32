// jtag.cpp —— 芯片外面的调试接头。在 127.0.0.1 上等 OpenOCD 连过来，照它发来的字符扳动 TCK、TMS、TDI 三根线，把 TDO 回给它。
// 换成真的板子，这里就是一个 USB 转 JTAG 的小盒子。OpenOCD 把这种“一个字符动一次线”的接法叫 remote_bitbang：
//     '0' – '7'  三根线的新值：4 × TCK + 2 × TMS + TDI        'R'  看一眼 TDO，回一个 '0' 或者 '1'
//     'r' – 'u'  两根复位线，这里没有接        'B' 'b'  灯，不管它        'Q'  再见
// 除了照做，它还在旁边跟着数 TAP 走到了哪个状态，把每一趟扫描翻译成人话（--jtag-log）。
// build: HAS_JTAG
#include <arpa/inet.h>
#include <fcntl.h>
#include <netinet/tcp.h>
#include <poll.h>
#include <sys/socket.h>
#include <unistd.h>

#include <cerrno>
#include <cstdarg>
#include <chrono>
#include <csignal>
#include <cstdio>
#include <cstring>
#include <deque>
#include <fstream>
#include <map>
#include <sstream>

#include "model.h"

namespace {
// ───────────────────────── 跟着 TMS 走的状态机 ─────────────────────────
enum State { RESET, IDLE, SEL_DR, CAP_DR, SH_DR, EX1_DR, PAU_DR, EX2_DR, UPD_DR, SEL_IR, CAP_IR, SH_IR, EX1_IR, PAU_IR, EX2_IR, UPD_IR };
const State NEXT[16][2] = {                                   // [现在的状态][TMS]
    {IDLE, RESET},    {IDLE, SEL_DR},   {CAP_DR, SEL_IR}, {SH_DR, EX1_DR}, {SH_DR, EX1_DR}, {PAU_DR, UPD_DR}, {PAU_DR, EX2_DR}, {SH_DR, UPD_DR},
    {IDLE, SEL_DR},   {CAP_IR, RESET},  {SH_IR, EX1_IR},  {SH_IR, EX1_IR}, {PAU_IR, UPD_IR}, {PAU_IR, EX2_IR}, {SH_IR, UPD_IR}, {IDLE, SEL_DR}};

// ───────────────────────── DMI 寄存器的名字和字段 ─────────────────────────
const std::map<unsigned, const char*> REG = {
    {0x04, "data0"}, {0x05, "data1"}, {0x10, "dmcontrol"}, {0x11, "dmstatus"}, {0x12, "hartinfo"}, {0x16, "abstractcs"}, {0x17, "command"},
    {0x18, "abstractauto"}, {0x1d, "nextdm"}, {0x32, "dmcs2"}, {0x38, "sbcs"}, {0x39, "sbaddress0"}, {0x3c, "sbdata0"}, {0x40, "haltsum0"}};
struct Field { unsigned reg, hi, lo; const char* name; };
const Field FIELDS[] = {
    {0x10, 31, 31, "haltreq"}, {0x10, 30, 30, "resumereq"}, {0x10, 28, 28, "ackhavereset"}, {0x10, 26, 26, "hasel"}, {0x10, 25, 6, "hartsel"},
    {0x10, 1, 1, "ndmreset"}, {0x10, 0, 0, "dmactive"},
    {0x11, 24, 24, "ndmresetpending"}, {0x11, 19, 19, "havereset"}, {0x11, 17, 17, "resumeack"}, {0x11, 13, 13, "unavail"}, {0x11, 11, 11, "running"},
    {0x11, 9, 9, "halted"}, {0x11, 3, 0, "version"},
    {0x16, 28, 24, "progbufsize"}, {0x16, 12, 12, "busy"}, {0x16, 10, 8, "cmderr"}, {0x16, 3, 0, "datacount"},
    {0x38, 22, 22, "sbbusyerror"}, {0x38, 21, 21, "sbbusy"}, {0x38, 20, 20, "sbreadonaddr"}, {0x38, 19, 17, "sbaccess"}, {0x38, 16, 16, "sbautoincrement"},
    {0x38, 15, 15, "sbreadondata"}, {0x38, 14, 12, "sberror"}};

std::string text(const char* fmt, ...) __attribute__((format(printf, 1, 2)));
std::string text(const char* fmt, ...) {
    char buf[200];
    va_list ap;
    va_start(ap, fmt);
    std::vsnprintf(buf, sizeof buf, fmt, ap);
    va_end(ap);
    return buf;
}
std::string reg_name(unsigned a) { return REG.count(a) ? REG.at(a) : text("%02x", a); }
std::string explain(unsigned reg, uint32_t v) {               // 寄存器的值里不是 0 的字段；command 单独翻译
    if (reg == 0x17) {
        const unsigned type = v >> 24, no = v & 0xffff;
        const char* const dir = v >> 16 & 1 ? "写" : "读";
        if (type == 0) return text("%s%s", dir, !(v >> 17 & 1) ? "（什么也不传）" : no >= 0x1000 ? text("寄存器 x%u", no - 0x1000).c_str() : text(" CSR %03x", no).c_str());
        if (type == 2) return text("%s存储器，%u 个字节%s", dir, 1u << (v >> 20 & 7), v >> 19 & 1 ? "，地址往前走" : "");
        return "不认识的命令";
    }
    std::string s;
    for (const Field& f : FIELDS) {
        const uint32_t x = v >> f.lo & uint32_t((1ull << (f.hi - f.lo + 1)) - 1);
        if (f.reg == reg && x) s += (s.empty() ? "" : " ") + (f.hi == f.lo ? std::string(f.name) : text("%s=%u", f.name, x));
    }
    return s;
}

struct Jtag : SimModel {
    const char* help() const override {
        return "JTAG（编译时要带 HAS_JTAG=1）\n"
               "  --jtag 端口      在 127.0.0.1 的这个端口上等 OpenOCD（remote_bitbang）；0 = 随便挑一个，打印出来\n"
               "  --jtag-div N     TCK 的每个电平保持几个时钟周期（默认 3，TCK 就是时钟的六分之一）\n"
               "  --jtag-log 文件  把每一趟扫描翻译出来，一趟一行\n"
               "  --jtag-play 文件 不等人连，照文件里写的去扫描（写法看 debug/play/halt.txt）\n"
               "  --jtag-wait      调试器连上来以后才开始给时钟：程序从第一条指令起就在它眼皮底下\n"
               "  --jtag-once      调试器一断开就结束仿真\n"
               "  --jtag-limit 秒  过了这么久（墙上的钟）就结束仿真，默认 3600；免得忘了关\n"
               "  --jtag-fault X   故意接错：tdo0、tdo1（TDO 一直是 0 / 1）、swap（TMS 和 TDI 接反）、reset（复位键一直按着）\n";
    }
    bool option(const std::string& name, Args& a) override {
        if (name == "--jtag") port = int(number(a.next()));
        else if (name == "--jtag-div") div = unsigned(number(a.next()));
        else if (name == "--jtag-log") log_path = a.next();
        else if (name == "--jtag-play") play(a.next());
        else if (name == "--jtag-wait") wait = true;
        else if (name == "--jtag-once") once = true;
        else if (name == "--jtag-limit") limit = double(number(a.next()));
        else if (name == "--jtag-fault") fault = a.next();
        else return false;
        if (!fault.empty() && fault != "tdo0" && fault != "tdo1" && fault != "swap" && fault != "reset") die("--jtag-fault 不认识 " + fault);
        if (div == 0) die("--jtag-div 至少是 1");
        return active = true;
    }

    void start(Vsoc_top& top) override {
        if (!log_path.empty() && !(log = std::fopen(log_path.c_str(), "w"))) die("写不了 " + log_path);
        if (port >= 0) listen_here();
        if (fault == "reset") top.rst = 1;
        began = std::chrono::steady_clock::now();
        while (wait && server >= 0 && client < 0 && !stop_requested) {
            refill();
            pollfd p{server, POLLIN, 0};
            if (client < 0) ::poll(&p, 1, 100);
        }
        hold = 0;
    }

    // 每个时钟周期最多动一次线；看 TDO 不花时间
    void before(Vsoc_top& top, uint64_t cycle) override {
        now = cycle;
        if (hold) { hold--; return; }
        for (;;) {
            if (at == in.size() && !refill()) return;
            const char c = in[at++];
            if (c >= '0' && c <= '7') { drive(top, unsigned(c - '0'), cycle); hold = div - 1; return; }
            if (c == 'R') out += tdo(top) ? '1' : '0';
            else if (c == 'W') { hold = waits.front(); waits.pop_front(); return; }     // 剧本里的“等”
            else if (c == 'Q') hang_up();
            else if (c == 'X') { stop_requested = true; return; }
        }
    }

    // 程序写了关机口，仿真到这里本来就结束了。可是调试器还连着呢：真的板子不会因为程序跑完就断电。
    // 所以接着给时钟，直到它离开；它也可以复位，把程序从头再跑一遍
    bool finish(Vsoc_top& top) override {
        const uint64_t end = now;
        while (client >= 0 && !stop_requested) {
            for (SimModel* m : all()) m->before(top, now);
            top.eval();
            top.clk = 1, top.eval();
            for (SimModel* m : all()) m->after(top, now);
            top.clk = 0, now++;
        }
        if (now != end) std::fflush(stdout);
        if (log) std::fclose(log);
        if (client >= 0) ::close(client);
        if (server >= 0) ::close(server);
        return true;
    }

private:
    int port = -1, server = -1, client = -1;
    unsigned div = 3, hold = 0, quiet = 16;
    uint64_t now = 0;
    double limit = 3600;
    bool once = false, wait = false;
    std::string log_path, fault, in, out;                    // in：收到、还没有做的字符，从 at 开始；out：要回给对面的
    size_t at = 0;
    std::deque<unsigned> waits;
    FILE* log = nullptr;
    std::chrono::steady_clock::time_point began;

    // ───────────────────────── 引脚 ─────────────────────────
    bool tdo(Vsoc_top& top) const { return fault == "tdo0" ? false : fault == "tdo1" ? true : top.jtag_tdo; }
    void drive(Vsoc_top& top, unsigned pins, uint64_t cycle) {
        const bool tck = pins & 4, tms = pins & 2, tdi = pins & 1;
        if (tck && !top.jtag_tck) edge(tms, tdi, tdo(top), cycle);
        top.jtag_tck = tck, top.jtag_tms = fault == "swap" ? tdi : tms, top.jtag_tdi = fault == "swap" ? tms : tdi;
    }

    // ───────────────────────── 旁听：TCK 的每个上升沿 ─────────────────────────
    State state = RESET;
    uint64_t tcks = 0, sent = 0, got = 0;
    unsigned bits = 0, ir = 1, asked = 0;                    // asked：上一次 dmi 扫描要的是哪个寄存器
    bool halted = false;                                     // 从 dmstatus 的回答里看来的：处理器停着，可以歇一歇
    void edge(bool tms, bool tdi, bool out_bit, uint64_t cycle) {
        tcks++;
        if (state == RESET) ir = 1;
        if (state == CAP_DR || state == CAP_IR) bits = 0, sent = got = 0;
        if ((state == SH_DR || state == SH_IR) && bits < 64) sent |= uint64_t(tdi) << bits, got |= uint64_t(out_bit) << bits, bits++;
        if (state == UPD_IR) {
            ir = unsigned(sent) & 31;
            note(cycle, text("ir  %02x %s", ir, ir == 1 ? "IDCODE" : ir == 0x10 ? "dtmcs" : ir == 0x11 ? "dmi" : "BYPASS"));
        }
        if (state == UPD_DR) scanned(cycle);
        state = NEXT[state][tms];
    }
    void scanned(uint64_t cycle) {
        if (ir != 0x11 || bits != 41) {
            note(cycle, text("dr  %2u 位  送 %0*llx  收 %0*llx", bits, int(bits + 3) / 4, (unsigned long long)sent, int(bits + 3) / 4, (unsigned long long)got));
            return;
        }
        const unsigned op = sent & 3, addr = unsigned(sent >> 34), stat = got & 3;
        const uint32_t data = uint32_t(sent >> 2), answer = uint32_t(got >> 2);
        if (stat == 0 && asked == 0x11) halted = answer >> 9 & 1;
        std::string s = op == 1 ? text("读 %-10s", reg_name(addr).c_str()) : op == 2 ? text("写 %-10s %08x", reg_name(addr).c_str(), data) : "只收结果";
        if (op == 2) s += "  " + explain(addr, data);
        if (stat == 3) s += "    ← 太早了，上一次还没有做完；这一趟作废";
        else if (asked) s += text("    ← %s = %08x  ", reg_name(asked).c_str(), answer) + explain(asked, answer);
        note(cycle, "dmi " + s);
        if (op == 2 && addr == 0x10 && data >> 30 & 1) halted = false;
        if (stat == 0) asked = op == 1 ? addr : 0;
    }
    void note(uint64_t cycle, const std::string& s) {
        if (log) std::fprintf(log, "%9llu %8llu  %s\n", (unsigned long long)cycle, (unsigned long long)tcks, s.c_str());
    }

    // ───────────────────────── 网络 ─────────────────────────
    void listen_here() {
        std::signal(SIGPIPE, SIG_IGN);
        server = ::socket(AF_INET, SOCK_STREAM, 0);
        const int yes = 1;
        ::setsockopt(server, SOL_SOCKET, SO_REUSEADDR, &yes, sizeof yes);
        sockaddr_in where{};
        where.sin_family = AF_INET;
        where.sin_addr.s_addr = htonl(INADDR_LOOPBACK);      // 只有这台电脑自己连得上
        where.sin_port = htons(uint16_t(port));
        if (::bind(server, reinterpret_cast<sockaddr*>(&where), sizeof where) || ::listen(server, 1))
            die(text("127.0.0.1:%d 用不了：%s（是不是另一个仿真还开着？）", port, std::strerror(errno)));
        socklen_t len = sizeof where;
        ::getsockname(server, reinterpret_cast<sockaddr*>(&where), &len);
        ::fcntl(server, F_SETFL, O_NONBLOCK);
        std::printf("JTAG：在 127.0.0.1:%d 等调试器\n", ntohs(where.sin_port));
        std::fflush(stdout);
    }
    void hang_up() {
        if (client >= 0) ::close(client);
        client = -1, in.clear(), at = 0, out.clear(), halted = false;
        if (once) stop_requested = true;
    }
    // 手上的字符用完了：把攒着的回答送出去，再看看有没有新的。没有就过一会儿再来，不要每个周期都去问操作系统
    bool refill() {
        in.clear(), at = 0;
        if (server < 0) return false;
        while (client >= 0 && !out.empty()) {
            const ssize_t n = ::send(client, out.data(), out.size(), 0);
            if (n > 0) out.erase(0, size_t(n));
            else if (errno != EAGAIN && errno != EINTR) hang_up();
        }
        if (std::chrono::duration<double>(std::chrono::steady_clock::now() - began).count() > limit) {
            std::printf("\nJTAG：到了 --jtag-limit 的 %.0f 秒\n", limit);
            stop_requested = true;
            return false;
        }
        if (client < 0) {
            client = ::accept(server, nullptr, nullptr);
            if (client < 0) { hold = 2000; return false; }
            const int yes = 1;
            ::setsockopt(client, IPPROTO_TCP, TCP_NODELAY, &yes, sizeof yes);
            ::fcntl(client, F_SETFL, O_NONBLOCK);
        }
        if (halted) {                                        // 处理器停着，等人敲键盘：让出电脑，别空转
            pollfd p{client, POLLIN, 0};
            ::poll(&p, 1, 5);
        }
        char buf[4096];
        const ssize_t n = ::recv(client, buf, sizeof buf, 0);
        if (n > 0) return in.assign(buf, size_t(n)), quiet = 16, true;
        if (n == 0 || (errno != EAGAIN && errno != EINTR)) return hang_up(), false;
        hold = quiet;
        if (quiet < 1000) quiet *= 2;
        return false;
    }

    // ───────────────────────── 剧本 ─────────────────────────
    //   reset               TMS = 1 走 5 个 TCK，再进 Run-Test/Idle
    //   ir 11 · dr 32 0     扫描指令寄存器（5 位）· 扫描数据寄存器：几位，送什么（十六进制）
    //   dmi r dmstatus · dmi w dmcontrol 80000001 · dmi -        一次 DMI 访问；- 是只收结果
    //   idle 3 · wait 200   在 Run-Test/Idle 里走 3 个 TCK · TCK 停着，等 200 个时钟周期
    void clock(bool tms, bool tdi) { in += char('0' + 2 * tms + tdi), in += char('4' + 2 * tms + tdi); }
    void scan(bool is_ir, unsigned n, uint64_t v) {
        clock(1, 0);
        if (is_ir) clock(1, 0);
        clock(0, 0), clock(0, 0);
        for (unsigned i = 0; i < n; i++) clock(i == n - 1, v >> i & 1);
        clock(1, 0), clock(0, 0), in += '0';
    }
    void play(const std::string& path) {
        std::ifstream f(path);
        if (!f) die("打不开 " + path);
        std::string line, word, a, b, c;
        for (unsigned no = 1, now = 0; std::getline(f, line); no++) {
            std::istringstream s(line.substr(0, line.find('#')));
            if (!(s >> word)) continue;
            a.clear(), b.clear(), c.clear(), s >> a >> b >> c;
            const auto hex = [&](const std::string& t) { return std::strtoull(t.c_str(), nullptr, 16); };
            if (word == "reset") { for (int i = 0; i < 5; i++) clock(1, 0); clock(0, 0), in += '0', now = 1; }
            else if (word == "ir") scan(true, 5, now = unsigned(hex(a)));
            else if (word == "dr") scan(false, unsigned(number(a)), hex(b));
            else if (word == "idle") for (uint64_t n = number(a); n > 0; n--) clock(0, 0);
            else if (word == "wait") in += 'W', waits.push_back(unsigned(number(a)));
            else if (word == "stop") in += 'X';
            else if (word == "dmi") {
                if (now != 0x11) scan(true, 5, now = 0x11);
                uint64_t reg = 0;
                for (const auto& [n, name] : REG) if (b == name) reg = n;
                if (!b.empty() && !reg) reg = hex(b);
                scan(false, 41, a == "r" ? reg << 34 | 1 : a == "w" ? reg << 34 | hex(c) << 2 | 2 : 0);
            } else die(text("%s 第 %u 行看不懂：", path.c_str(), no) + line);
        }
        in += 'W', waits.push_back(20);
    }
} jtag;
}  // namespace
