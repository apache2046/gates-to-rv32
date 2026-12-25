// main.cpp —— 命令行：装载程序，一直执行到停机，打印想看的东西。
#include "rv32.h"

#include <poll.h>
#include <termios.h>
#include <unistd.h>

#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <ctime>
#include <fstream>
#include <map>
#include <unordered_map>

namespace {
const char* const USAGE = R"(用法：iss [选项] 程序.elf | 程序.hex | 程序.bin
地址与指令集
  --map platform   （默认）RAM 从 0x80000000 开始；RV32IMAC，有 CSR、M 态和 U 态
  --map small      64 KiB RAM 从 0 开始；只有 RV32I，没有 CSR；执行到 ebreak 停机
                   设备地址两种都一样：CLINT 0x02000000，PLIC 0x0c000000，串口 0x10000000，关机口 0x00100000
  --isa 名字       例如 rv32imacu_zicsr_zifencei_zicntr（u = 有用户态）；写在 --map 后面
  --ram 大小       例如 64K、128M          --pc 地址        从这里开始执行（默认：RAM 起点；ELF 用自己的入口）
  --time-div N     每 N 条指令 mtime 加 1  --misaligned     硬件直接完成不对齐的 load / store（默认引发异常）
  --load 文件@地址 再装一个文件            --dtb 文件       设备树：放在 RAM 末尾，a0 = 0，a1 = 它的地址
  --device 地址:大小    把一段地址当作设备（读出 0），不报访问错误
运行与输入
  --max N          最多执行 N 条指令
  --input 文字     一开始就放进串口的输入（\n 表示回车）
  --script 文件    照剧本操作串口："< 文字" 一行是等输出里出现这段文字，"> 文字" 一行是敲进这段文字和回车；
                   结束时报告每段文字是执行到大约多少条指令时等到的
                   两个都不给时，终端就是串口；先按 Ctrl-A 再按 x 退出
观察
  --trace          每条指令打印一行：第几条（从 1 数起）、pc、机器码、反汇编、改了什么
  --lines 文件     每条指令写一行退休记录，格式和 rvsim.py --lines 相同
  --regs           结束时打印寄存器        --mem 地址:字数  结束时打印一段内存（可以给多次）
  --expect a0=55,gp=1   结束时检查寄存器，不符则退出码为 1
  --stats          结束时统计：各种指令、CSR、trap 各出现多少次
  --quiet          不打印最后的汇总
退出码  0 正常停机；程序写进关机口的代码；1 --expect 不符；2 出错；3 没有停机（到了 --max，或停在 wfi 等不到中断）
)";

[[noreturn]] void die(const std::string& why) {
    std::fprintf(stderr, "iss：%s\n", why.c_str());
    std::exit(2);
}

uint32_t number(const std::string& text) {                       // 十进制、0x…、负数，末尾可以带 K / M
    char* end = nullptr;
    const long long v = std::strtoll(text.c_str(), &end, 0);
    const int shift = *end == 'K' ? 10 : *end == 'M' ? 20 : 0;
    if (end == text.c_str() || end[shift ? 1 : 0] != 0) die("看不懂的数：" + text);
    return uint32_t(v << shift);
}

// "左边:数"
std::pair<std::string, uint32_t> split(const std::string& text, char mark, const char* usage) {
    const size_t at = text.rfind(mark);
    if (at == std::string::npos) die(std::string("写法应当是 ") + usage + "，而不是 " + text);
    return {text.substr(0, at), number(text.substr(at + 1))};
}

// ── 串口的另一头：终端、一段文字，或者一份剧本 ──
class Console {
public:
    bool interactive = false;

    void open_terminal() {
        interactive = isatty(STDIN_FILENO) && tcgetattr(STDIN_FILENO, &saved) == 0;
        if (!interactive) return;
        termios raw = saved;                                     // 每个按键立刻送给程序，由程序自己回显
        raw.c_lflag &= ~tcflag_t(ICANON | ECHO | ISIG);
        raw.c_iflag &= ~tcflag_t(ICRNL | IXON);
        tcsetattr(STDIN_FILENO, TCSANOW, &raw);
    }
    ~Console() { if (interactive) tcsetattr(STDIN_FILENO, TCSANOW, &saved); }

    void open_script(const std::string& path) {
        std::ifstream f(path);
        if (!f) die("打不开 " + path);
        for (std::string line; std::getline(f, line);)
            if (line.size() > 1 && (line[0] == '<' || line[0] == '>'))
                script.push_back({line[0], line.substr(2)});
    }

    // 把程序的输出送到屏幕，把新的输入送进串口。返回 false 表示用户要退出。count：已经执行了多少条指令
    bool exchange(Bus& bus, uint64_t count) {
        std::fwrite(bus.uart_tx.data(), 1, bus.uart_tx.size(), stdout);
        if (!bus.uart_tx.empty()) std::fflush(stdout);
        if (!script.empty()) seen += bus.uart_tx;
        bus.uart_tx.clear();
        for (; !script.empty(); script.pop_front()) {
            const auto& [kind, text] = script.front();
            const size_t at = kind == '<' ? seen.find(text) : 0;
            if (at == std::string::npos) break;                  // 等的文字还没有出现
            if (kind == '<') seen.erase(0, at + text.size()), reached.push_back({text, count});
            else type(bus, text + "\n");
        }
        char ch;
        for (pollfd p{STDIN_FILENO, POLLIN, 0}; interactive && poll(&p, 1, 0) > 0;) {
            if (::read(STDIN_FILENO, &ch, 1) != 1) return false; // 终端没有了：不能自己一直空转下去
            if (escape && ch == 'x') return false;
            escape = ch == 1 && !escape;                         // Ctrl-A
            if (!escape) type(bus, std::string(1, ch));
        }
        return true;
    }
    void report() const {
        for (const auto& [text, count] : reached)
            std::printf("剧本：等到“%s”，约 %.1f 百万条指令\n", text.c_str(), double(count) / 1e6);
        if (script.empty()) return;
        const auto& [kind, text] = script.front();
        std::printf("剧本：还没有做完，停在 %c %s\n", kind, text.c_str());
    }
    static void type(Bus& bus, const std::string& text) {
        bus.uart_rx.insert(bus.uart_rx.end(), text.begin(), text.end());
        bus.update_irq();
    }

private:
    termios saved{};
    bool escape = false;
    std::deque<std::pair<char, std::string>> script;
    std::string seen;                                            // 上一次匹配之后的输出
    std::vector<std::pair<std::string, uint64_t>> reached;       // 每段等到了的文字，那时执行了多少条指令
};

// ── --stats：先按机器码计数（一个程序里不同的机器码并不多），结束时再归到助记符和 CSR 上 ──
struct Stats {
    std::unordered_map<uint32_t, uint64_t> by_insn;
    std::map<std::string, uint64_t> traps;
    uint64_t total = 0, user = 0;

    void add(const Retire& r, uint32_t priv) {
        total++;
        user += priv == PRIV_U;
        if (r.intr && !r.trap) traps[cause_name(r.cause)]++;
        if (r.trap) traps[std::string(cause_name(r.cause)) + "：" + disasm(r.insn, r.pc)]++;
        else by_insn[r.insn]++;
    }
    static void print(const char* title, const std::map<std::string, uint64_t>& table,
                      uint64_t total) {
        std::vector<std::pair<std::string, uint64_t>> rows(table.begin(), table.end());
        std::stable_sort(rows.begin(), rows.end(),
                         [](auto& a, auto& b) { return a.second > b.second; });
        std::printf("%s（%zu 种）\n", title, rows.size());
        for (const auto& [name, n] : rows)
            std::printf("%14llu  %6.2f%%  %s\n", (unsigned long long)n,
                        100.0 * double(n) / double(total), name.c_str());
    }
    void report() const {
        std::map<std::string, uint64_t> names, csrs;
        uint64_t compressed = 0;
        for (const auto& [insn, n] : by_insn) {
            names[insn_name(insn) ? insn_name(insn) : "自定义指令"] += n;
            if ((insn & 3) != 3) compressed += n;
            const uint32_t f3 = bits(insn, 14, 12);
            const uint32_t rs1 = bits(insn, 19, 15), rd = bits(insn, 11, 7);
            if ((insn & 0x7f) != OP_SYSTEM || f3 == 0) continue;
            const bool writes = (f3 & 3) == 1 || rs1 != 0, reads = (f3 & 3) != 1 || rd != 0;
            const std::string text = disasm(insn, 0);            // csrrw rd, 名字, rs1：取中间那一段
            const std::string name = text.substr(text.find(", ") + 2,
                                                 text.rfind(", ") - text.find(", ") - 2);
            csrs[name + (reads && writes ? "  读写" : reads ? "  读" : "  写")] += n;
        }
        std::printf("── 统计 ──\n用户态的指令占 %.2f%%，压缩指令占 %.2f%%\n", 100.0 * double(user) / double(total),
                    100.0 * double(compressed) / double(total));
        print("指令", names, total);
        print("CSR", csrs, total);
        print("trap", traps, total);
    }
};

// --expect a0=55,gp=1：返回有几个不符
int check_registers(const Hart& hart, const std::string& expect) {
    int bad = 0;
    for (size_t at = 0, end; at < expect.size(); at = end + 1) {
        end = std::min(expect.find(',', at), expect.size());
        const auto [name, want] = split(expect.substr(at, end - at), '=', "寄存器=数");
        uint32_t i = 0;
        while (i < 32 && name != REG_NAME[i] && name != "x" + std::to_string(i)) i++;
        if (i == 32) die("没有这个寄存器：" + name);
        if (hart.x[i] == want) continue;
        std::printf("FAIL  %s = 0x%08x，应为 0x%08x\n", name.c_str(), hart.x[i], want);
        bad++;
    }
    return bad;
}
}  // namespace

int main(int argc, char** argv) {
    Config cfg = Config::platform();
    std::string program, dtb, lines_path, expect, input, script, error;
    std::vector<std::string> loads, mems;
    bool trace = false, regs = false, quiet = false, want_stats = false;
    uint64_t max = ~0ull;
    uint32_t entry = 0, ignored;
    bool pc_given = false;

    for (int i = 1; i < argc; i++) {
        const std::string opt = argv[i];
        const auto arg = [&]() -> std::string {
            if (++i >= argc) die(opt + " 后面缺一个参数");
            return argv[i];
        };
        if (opt == "--map") {
            const std::string name = arg();
            if (name != "small" && name != "platform") die("--map 只有 small 和 platform 两种");
            cfg = name == "small" ? Config::small() : Config::platform();
        } else if (opt == "--isa") {
            if (!cfg.set_isa(arg())) die(std::string("看不懂的指令集名字：") + argv[i]);
        } else if (opt == "--device") {
            const auto [base, size] = split(arg(), ':', "地址:大小");
            cfg.devices.push_back({Device::OTHER, number(base), size});
        } else if (opt == "--ram") cfg.ram_size = number(arg());
        else if (opt == "--pc") entry = number(arg()), pc_given = true;
        else if (opt == "--time-div") cfg.time_div = number(arg());
        else if (opt == "--misaligned") cfg.misaligned = true;
        else if (opt == "--load") loads.push_back(arg());
        else if (opt == "--dtb") dtb = arg();
        else if (opt == "--max") max = std::strtoull(arg().c_str(), nullptr, 0);
        else if (opt == "--input") input = arg();
        else if (opt == "--script") script = arg();
        else if (opt == "--trace") trace = true;
        else if (opt == "--lines") lines_path = arg();
        else if (opt == "--regs") regs = true;
        else if (opt == "--mem") mems.push_back(arg());
        else if (opt == "--expect") expect = arg();
        else if (opt == "--stats") want_stats = true;
        else if (opt == "--quiet") quiet = true;
        else if (opt == "--help" || opt == "-h") return std::fputs(USAGE, stdout), 0;
        else if (opt[0] == '-') die("不认识的选项 " + opt + "（--help 看用法）");
        else program = opt;
    }
    if (program.empty()) return std::fputs(USAGE, stderr), 2;

    // ── 装载 ──
    Bus bus(cfg);
    Hart hart(cfg, bus);
    if (!bus.load_file(program, cfg.ram_base, hart.pc, error)) die(error);
    if (pc_given) hart.pc = entry;
    for (const std::string& item : loads) {
        const auto [path, addr] = split(item, '@', "文件@地址");
        if (!bus.load_file(path, addr, ignored, error)) die(error);
    }
    if (!dtb.empty()) {
        std::ifstream f(dtb, std::ios::binary | std::ios::ate);
        const uint32_t where = (cfg.ram_base + cfg.ram_size - uint32_t(f.tellg())) & ~63u;
        if (!f || !bus.load_file(dtb, where, ignored, error)) die("装不下设备树 " + dtb);
        hart.x[10] = 0, hart.x[11] = where;
    }
    Console console;
    for (size_t at; (at = input.find("\\n")) != std::string::npos;) input.replace(at, 2, "\n");
    Console::type(bus, input);
    if (!script.empty()) console.open_script(script);
    else if (input.empty()) console.open_terminal();
    FILE* lines = lines_path.empty() ? nullptr : std::fopen(lines_path.c_str(), "w");
    if (!lines_path.empty() && !lines) die("写不了 " + lines_path);

    // ── 运行：每跑一小段，处理一次输入输出 ──
    Stats stats;
    const char* stuck = nullptr;                                 // 不可能再往下走了，说明原因
    const std::clock_t t0 = std::clock();                        // 占用处理器的时间：电脑忙不忙，它都差不多
    while (!bus.finished && !hart.halted && !stuck && hart.count < max) {
        const uint64_t until = std::min(max, hart.count + 16384);
        while (hart.count < until && !bus.finished && !hart.halted) {
            const Retire& r = hart.step();
            if (trace) std::printf("%s\n", trace_text(hart.count, r).c_str());
            if (lines) std::fprintf(lines, "%s\n", retire_line(r).c_str());
            if (want_stats) stats.add(r, hart.priv);
            if (r.trap && r.next_pc == r.pc) { stuck = "死循环：handler 的第一条指令自己又引发异常"; break; }
            if (hart.waiting) break;
        }
        if (!console.exchange(bus, hart.count)) break;
        if (!hart.waiting || (bus.mip & hart.mie)) continue;
        // 停在 wfi，又没有中断在等：把时间直接拨到下一次定时器中断
        const bool timer = (hart.mie & MIP_TIMER) && bus.mtimecmp != ~0ull;
        pollfd p{STDIN_FILENO, POLLIN, 0};
        if (console.interactive && poll(&p, 1, timer ? 10 : -1) > 0) continue;   // 有人坐在终端前：真的歇一会儿
        if (timer) bus.mtime = std::max(bus.mtime, bus.mtimecmp), bus.update_irq();
        else stuck = "停在 wfi：没有任何中断会到来";
    }
    const double secs = double(std::clock() - t0) / CLOCKS_PER_SEC;
    console.exchange(bus, hart.count);
    if (lines) std::fclose(lines);

    // ── 汇报 ──
    if (!hart.error.empty()) die(hart.error);
    if (!quiet) {
        if (hart.halted) std::printf("停机：ebreak");
        else if (bus.finished) std::printf("停机：程序写了关机口，代码 %d", bus.exit_code);
        else std::printf("%s", stuck ? stuck : "没有停机");
        std::printf("，pc = 0x%08x，共执行 %llu 条指令", hart.pc, (unsigned long long)hart.count);
        if (secs > 0.05) std::printf("，处理器时间 %.2f 秒，每秒 %.0f 百万条", secs,
                                     double(hart.count) / secs / 1e6);
        std::printf("\n");
        console.report();
    }
    for (int i = 0; regs && i < 32; i++)
        std::printf("%3s %-4s %08x%s", ("x" + std::to_string(i)).c_str(), REG_NAME[i], hart.x[i],
                    i % 4 == 3 ? "\n" : "   ");
    for (const std::string& item : mems) {
        const auto [base, n] = split(item, ':', "地址:字数");
        for (uint32_t i = 0, a = number(base) & ~3u; i < n && bus.in_ram(a, 4); i++, a += 4)
            std::printf("mem[%08x] = %02x%02x%02x%02x\n", a, bus.at(a)[3], bus.at(a)[2],
                        bus.at(a)[1], bus.at(a)[0]);
    }
    if (want_stats) stats.report();
    const bool stopped = bus.finished || hart.halted;
    const int bad = check_registers(hart, expect);
    if (!expect.empty() && !bad && stopped) std::printf("PASS  %s\n", expect.c_str());
    return bad ? 1 : !stopped ? 3 : std::min(bus.exit_code, 255);
}
