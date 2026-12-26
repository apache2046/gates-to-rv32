"""computer 一章的生成器：部件用的数据，录音里的数，几张数据图。数都来自 computer/rec/ 里的录音，录音归 computer/page/record.py 管。"""
from __future__ import annotations

import base64
import csv
import json
import re
from collections import Counter
from html import escape
from pathlib import Path

import chart
import markup
from genlib import GenError, chart_figure, data_block, gen, table

ROOT = Path(__file__).resolve().parents[2]
COMP = ROOT / "computer"


def rec(name: str) -> str:
    f = COMP / "rec" / name
    if not f.exists():
        raise GenError(f"没有录音 {f.relative_to(ROOT)}：python3 -B computer/page/record.py {name.split('.')[0]}")
    return f.read_text(encoding="utf-8")


def seconds(name: str) -> int:
    return json.loads(rec(f"{name}.json"))["seconds"]


def num(pattern: str, text: str, cast=float):
    m = re.search(pattern, text, re.M)
    if not m:
        raise GenError(f"没有找到 {pattern!r}\n{text[:400]}")
    return cast(m[1])


# ───────────────────────── 部件的数据 ─────────────────────────
def session() -> str:
    """登录以后的那一段 Linux 会话，原样，带着转义序列。"""
    return rec("linux.txt").split("\nPASS")[0]


@gen("computer_term_data")
def term_data(pg, pos, kw, cap):
    font = bytes(int(v, 16) for v in (COMP / "rtl/font.hex").read_text(encoding="utf-8").split())
    if len(font) != 2048:
        raise GenError(f"字库有 {len(font)} 个字节")
    log = session()
    ls = log[log.index("~ # ls --color"):log.index("~ # vi ")].rstrip("\n") + "\n~ # "
    vi = log[log.index("\x1b[?1049h"):log.index("\x1b[?1049l")]
    tapes = [("你好", "\x1b[2J\x1b[1;1H\x1b[1;33mHello\x1b[0m, G1\n> ", 1, "先擦屏，光标回到左上角，换成亮黄色写字，再换回来。"),
             ("颜色", "".join(f"\x1b[{c}m {c} \x1b[0m" for c in [*range(30, 38), *range(90, 98)]) + "\n" + "".join(f"\x1b[{c}m {c} \x1b[0m" for c in [*range(40, 48), *range(100, 108)]) + "\n", 0,
              "30 – 37、90 – 97 是字色，40 – 47、100 – 107 是底色。33 那个黄，其实是棕。"),
             ("滚动一行", "\x1b[25;1Hbottom line\n", 0, "光标在最后一行时换行：top 加 80，别的格子一个也没有动。"),
             ("写满一行", "\x1b[12;75H0123456789", 0, "写到第 80 列先停住，下一个字符来了才换行。老终端都这样。"),
             ("真的 ls", ls, 0, "这是仿真里 Linux 的 ls --color 说的话，原样。目录是蓝的，程序是绿的。"),
             ("真的 vi", vi, 0, "vi 用 ESC [ 行 ; 列 H 在屏幕上到处走，把整幅画面画出来。?1049h 是“换到另一块屏幕”，我们的终端不认得，跳过了。")]
    return data_block("computer-term", {"font": base64.b64encode(font).decode(), "tapes": [{"name": n, "bytes": b, "fresh": f, "why": w} for n, b, f, w in tapes]})


@gen("computer_bus_data")
def bus_data(pg, pos, kw, cap):
    out: dict[str, list] = {"pr": [], "pw": [], "fr": []}
    for kind, n, cycles, cmds, low in re.findall(r"^(pr|pw|fr)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)$", rec("bus.txt"), re.M):
        if int(n) != len(out[kind]) + 1:
            raise GenError("bus.txt 的次序不对")
        out[kind].append([int(cycles), int(cmds), int(low)])
    if {len(v) for v in out.values()} != {64}:
        raise GenError("bus.txt 不完整")
    return data_block("computer-bus", out)


MAP = [  # id、名字、板子上叫什么、基地址、多大 (F, C)、引脚的组、寄存器名字的前缀、说明、点它时先看哪个偏移
    ("ram", "内存", "", 0x8000_0000, (128 << 10, 8 << 20), "", "", "程序装在这里运行。F：片上的四块大 RAM。C：就是 PSRAM，隔着 cache，所以和 0x3000_0000 是同一片。", 0),
    ("sram", "片上 RAM", "", 0x4000_0000, (0, 4 << 10), "", "", "只有 C 有。开机时放栈；擦写 flash 的那几条指令也要搬到这里来跑，因为那时候 PSRAM 用不了。", 0),
    ("psram", "PSRAM", "PSRAM", 0x3000_0000, (8 << 20, 8 << 20), "qspi", "", "8 MB，不经过 cache。片选一次最多低 8 微秒，不然它来不及刷新。", 0),
    ("raw", "和 flash 原样交换", "", 0x2800_0000, (8, 8), "qspi", "", "擦写 flash 用：写一个字，八个 4 位原样送上四根线，同时收回来八个 4 位。", 0),
    ("flash", "flash", "flash", 0x2000_0000, (16 << 20, 16 << 20), "qspi", "", "16 MB，只读窗口。头 1 MB 是 FPGA 的位流，从 1 MB 起，每 1 MB 放一个程序。", 0x10_0000),
    ("id", "铭牌", "", 0x1009_0000, (4 << 10, 4 << 10), "", "ID_", "我是谁、时钟多快、内存多大、有没有中断和 cache。同一份程序靠它在两种芯片上跑。", 0),
    ("term", "字符内存", "显示器", 0x1008_0000, (8 << 10, 8 << 10), "vga", "", "终端的 80 × 25 格，一个字管一格：高 8 位颜色，低 8 位字符。平常不用碰它，往串口写就行；游戏要快，直接写。", 4 * (12 * 80 + 40)),
    ("sound", "声音", "声音", 0x1003_0000, (4 << 10, 4 << 10), "audio", "PWM_", "一半时间是 1 的方波，板子上用一个电阻一个电容滤成声音。", 8),
    ("spi", "SPI", "存储卡", 0x1002_0000, (4 << 10, 4 << 10), "sd", "SPI_", "存储卡的四根线。一次交换一个字节。", 0),
    ("gpio", "GPIO", "按键和灯", 0x1001_0000, (4 << 10, 4 << 10), "buttons led ext", "GPIO_", "OUT：[2:0] 灯，[13:8] 扩展口送什么，[21:16] 哪几根在送，[31] 把 JTAG 占的四根还给扩展口。IN：[4:0] 上下左右 A，[13:8] 扩展口。", 4),
    ("uart", "串口", "键盘和 USB", 0x1000_0000, (4 << 10, 4 << 10), "uart ps2", "UART_", "写一个字节，USB 线那头和终端同时听见；键盘敲的字也从这里来，和电脑敲来的分不出来。", 0),
    ("plic", "PLIC", "", 0x0c00_0000, (0, 4 << 20), "", "PLIC_", "中断控制器，只有 C 有。", 0),
    ("clint", "时钟", "", 0x0200_0000, (64 << 10, 64 << 10), "", "MTIME MSIP", "mtime 每秒走 12 500 000 下，两种芯片一样快。F 上只有这两个寄存器，没有中断。", 0xbff8),
    ("fin", "关机口", "", 0x0010_0000, (4 << 10, 4 << 10), "", "FINISHER", "写 7777 重新启动；写 5555 是“我做完了”，只有仿真听得懂。", 0),
    ("rom", "启动 ROM", "", 0x0000_1000, (4 << 10, 4 << 10), "", "", "处理器从这里开始。它把 flash 里的 1 号程序搬进内存，核对校验和，跳过去。", 0),
]
ONLY_C = {"MSIP", "MTIMECMP_LO", "MTIMECMP_HI"}


def registers() -> list[tuple[str, int, int, str]]:
    """头文件里的每个寄存器：名字、地址、几个字节、注释。"""
    text = "\n".join((ROOT / f).read_text(encoding="utf-8") for f in ("soc/sw/lib/soc.h", "soc/sw/lib/pwm.h", "soc/sw/lib/spi.h", "computer/sw/lib/g1.h"))
    bases = {k: int(v, 16) for k, v in re.findall(r"^#define\s+(\w+_BASE)\s+0x([0-9a-fA-F]+)u", text, re.M)}
    out = []
    for name, width, base, off, note in re.findall(r"^#define\s+(\w+)(?:\(\w+\))?\s+REG(8|32)\((\w+_BASE)(?:\s*\+\s*(0x[0-9a-fA-F]+|\d+))?[^)]*\)*[^/\n]*(?://\s*(.*))?$", text, re.M):
        out.append((name, bases[base] + int(off or "0", 0), int(width) // 8, re.sub(r"^(读写|只读|写 1 清零|写)\s*\|\s*", "", note.strip())))
    return out


@gen("computer_map_data")
def map_data(pg, pos, kw, cap):
    soc = (COMP / "rtl/g1_soc.sv").read_text(encoding="utf-8")
    with open(COMP / "pins.csv", encoding="utf-8") as f:
        pins = list(csv.DictReader(f))
    regs = registers()
    out = []
    for ident, name, part, base, (f_size, c_size), groups, prefix, what, show in MAP:
        want = f"32'h{base >> 16:04x}_{base & 0xffff:04x}"
        if ident not in ("psram", "raw") and want not in soc:                # PSRAM 和原样交换由 qspi_mem 按地址的第 28、27 位分，互连里没有它们
            raise GenError(f"{name} 的地址 {want} 在 g1_soc.sv 里没有")
        mine = [[a - base, n, w, note] for n, a, w, note in regs if prefix and any(n.startswith(p) for p in prefix.split()) and base <= a < base + max(f_size, c_size)]
        if prefix and not mine:
            raise GenError(f"{name} 一个寄存器也没有找到")
        mine.sort(key=lambda r: r[0])
        out.append({"id": ident, "name": name, "part": part, "base": base, "size": {"F": f_size, "C": c_size}, "on": [k for k, n in (("F", f_size), ("C", c_size)) if n], "what": what, "show": show,
                    "regs": mine, "pins": [[p["pin"], p["net"], p["what"]] for g in groups.split() for p in pins if p["group"] == g]})
    return data_block("computer-map", out)


# ───────────────────────── 录音里的数 ─────────────────────────
def timeline() -> list[tuple[float, int, str]]:
    out = []
    for t in rec("linux.tsv").split("\n"):
        f = t.split("\t", 2)
        if len(f) == 3:
            out.append((float(f[0]) / 1000, int(f[1]), f[2]))
    return out


def when(words: str) -> float:
    for t, _, s in timeline():
        if words in s:
            return t
    raise GenError(f"时间线里没有“{words}”")


def costs() -> dict[str, tuple[int, int]]:
    return {a: (int(b), int(c)) for a, b, c in (t.split("\t") for t in rec("cost.txt").strip().split("\n")[1:])}


def sweep() -> dict[tuple[int, int, int, int], tuple[float, float, float]]:
    """{(I-cache KB, D-cache KB, 行, 路): (秒, CPI, PSRAM 忙的百分比)}"""
    out = {}
    for t in rec("caches.txt").strip().split("\n")[1:]:
        v = t.split()
        out[tuple(map(int, v[:4]))] = (float(v[4]), float(v[7]), float(v[8]))
    return out


def facts() -> dict[str, str]:
    log, fit, f_story, c_story, slim = (rec(f"{n}.txt") for n in ("linux", "fit", "board_f", "board_c", "slim"))
    esc = re.findall(r"\x1b(?:\[[0-9;?]*[@-~]|.)", session())
    c, s = costs(), sweep()
    used = num(r"ICESTORM_LC:\s+(\d+)/", fit, int)
    pix = [float(v) for v in re.findall(r"^种子 \d：CLK25 能跑 ([\d.]+) MHz", fit, re.M)]
    cpu = [float(v) for v in re.findall(r"^种子 \d：.*u_chip\.clk 能跑 ([\d.]+) MHz", fit, re.M)]
    base, base_cpi, _ = s[4, 4, 32, 2]
    total, clocks, insns = num(r"变体 C，([\d.]+) 毫秒", log), num(r"处理器 (\d+) 个周期", log), num(r"(\d+) 条指令", log)
    story = r"PASS  tb_board：([\d.]+) us"
    free = num(r"^Mem:\s+\d+\s+\d+\s+(\d+)", log)                  # 单位是 KiB
    fat, lean = num(r"装不下：要 (\d+) 个", slim, int), num(r"：(\d+) / 5280 个逻辑单元", slim, int)
    bits = num(r"(\d+) 个字节。没有上板", fit, int)
    return {
        "login": f"{when('g1 login:'):.1f}", "kernel": f"{when('Linux version'):.1f}", "linux_all": f"{total / 1000:.1f}", "linux_clocks": f"{clocks / 1e6:.0f}", "linux_insns": f"{insns / 1e4:,.0f} 万",
        "free": f"{free / 1024:.1f}", "quiet": f"{when('Serial: 8250') - when('clocksource: Switched'):.1f}", "cpi": f"{base_cpi:.1f}", "esc_all": str(len(esc)), "bytes": f"{len(session().encode()):,}",
        "lc": str(used), "lc_pct": f"{100 * used / 5280:.0f}", "pix_lo": f"{min(pix):.2f}", "pix_hi": f"{max(pix):.2f}", "cpu_lo": f"{min(cpu):.2f}", "cpu_hi": f"{max(cpu):.2f}", "seeds": str(len(pix)),
        "sum_lut": str(c["合计"][0]), "fat": str(fat), "lean": str(lean), "fatbar": str(fat - used), "bar": str(lean - used),
        "ic8": f"{base - s[8, 4, 32, 2][0]:.1f}", "dc8": f"{base - s[4, 8, 32, 2][0]:.1f}", "line64": f"{s[8, 8, 64, 2][0]:.1f}", "line32": f"{s[8, 8, 32, 2][0]:.1f}", "busy": f"{s[4, 4, 32, 2][2]:.0f}",
        "f_ms": f"{num(story, f_story) / 1000:.1f}", "c_ms": f"{num(story, c_story) / 1000:.1f}",
        "f_wall": f"{seconds('board_f') / 60:.0f}", "c_wall": f"{seconds('board_c') / 60:.0f}", "bits": f"{bits:,}",
    }


def fill(text: str) -> str:
    """正文和图注里的 <<名字>> 换成录音里的数。"""
    f = facts()

    def sub(m):
        if m[1] not in f:
            raise GenError(f"没有 {m[1]} 这个数。有：{' '.join(f)}")
        return f[m[1]]
    return re.sub(r"<<(\w+)>>", sub, text)


@gen("computer_say")
def say(pg, pos, kw, cap):
    """@gen computer_say :: 一段正文，数从录音里来"""
    return "<p>" + markup.inline(fill(cap), pg) + "</p>"


# ───────────────────────── 图和表 ─────────────────────────
@gen("computer_linux")
def linux(pg, pos, kw, cap):
    """开机到登录提示，每一段用了几秒。每一段都从一句印出来的话开始，名字只说看得见的事。"""
    cuts = [("启动 ROM、监控程序、把内核搬进内存", 0.0), ("内核认机器：内存、中断、时钟", when("Linux version")),
            ("几乎不说话的一段", when("clocksource: Switched")), ("串口驱动，腾出内存", when("Serial: 8250")), ("init，到登录提示", when("Run /init")), ("", when("g1 login:"))]
    steps = [(n, x, y) for (n, x), (_, y) in zip(cuts, cuts[1:])]
    pic = chart.hbar_chart([(n, round(y - x, 2)) for n, x, y in steps], title="开机到登录提示，每一段用了几秒", unit=" 秒", w=720)
    return chart_figure(pg, [pic], fill(cap), ["哪一段", "从第几秒", "到第几秒", "用了"], [[escape(n), f"{x:.2f}", f"{y:.2f}", f"{y - x:.2f}"] for n, x, y in steps], ident="computer_linux", src="录音 rec/linux.tsv")


@gen("computer_caches")
def caches(pg, pos, kw, cap):
    s = sweep()
    sizes = [4, 8, 16, 32]
    pic = chart.line_chart([("加大 I-cache", [s[k, 4, 32, 2][0] for k in sizes]), ("加大 D-cache", [s[4, k, 32, 2][0] for k in sizes])], [f"{k} KB" for k in sizes], title="启动 Linux 到登录提示，要多少秒",
                           xlabel="另一个留在 4 KB", unit=" 秒", pw=380)
    rows = [[f"{i} KB", f"{d} KB", f"{line}", str(w), f"{v[0]:.1f}", f"{v[1]:.2f}", f"{v[2]:.0f}%"] for (i, d, line, w), v in s.items()]
    return chart_figure(pg, [pic], fill(cap), ["I-cache", "D-cache", "一行几个字节", "几路", "登录（秒）", "CPI", "PSRAM 忙"], rows, ident="computer_caches", align="rrrrrrr", src="录音 rec/caches.txt")


@gen("computer_cost")
def cost(pg, pos, kw, cap):
    c = {k: v for k, v in costs().items() if k != "合计"}
    rows = sorted(((k, v[0]) for k, v in c.items() if k != "其余"), key=lambda r: -r[1]) + [("其余", c["其余"][0])]
    pic = chart.hbar_chart(rows, title="变体 F：每一块用了多少个查找表", w=640)
    return chart_figure(pg, [pic], fill(cap), ["哪一块", "查找表", "触发器"], [[escape(k), str(c[k][0]), str(c[k][1])] for k, _ in rows], ident="computer_cost", src="录音 rec/cost.txt")


ESCAPES = [("m", "颜色：0 复原，1 加亮，30 – 37 字色 …", "认得"), ("H", "光标到第几行第几列", "认得"), ("K", "从光标擦到行末", "认得"), ("J", "从光标擦到屏幕末尾", "认得"), ("h l", "`?1049` 换到另一块屏幕、换回来", "不认得，跳过")]


@gen("computer_escapes")
def escapes(pg, pos, kw, cap):
    """录下来的 Linux 会话里，每一种转义序列出现了几次。"""
    seen = Counter()
    sample = {}
    for args, last in re.findall(r"\x1b\[([0-9;?]*)([@-~])", session()):
        key, one = "h l" if last in "hl" else last, f"ESC [ {args} {last}".replace("  ", " ")
        seen[key] += 1
        sample[key] = max(sample.get(key, ""), one, key=len)                # 参数写得最全的那一个
    rows = [[f"<code>{escape(sample[k])}</code>", markup.inline(what, pg), str(seen[k]), ok] for k, what, ok in ESCAPES if seen[k]]
    if sum(seen.values()) != sum(seen[k] for k, *_ in ESCAPES):
        raise GenError(f"有没有解释的转义序列：{seen}")
    return table(["例子", "意思", "出现几次", "我们的终端"], rows, "..r.")


WIRES = {"reset": "RST_N 少焊了上拉电阻", "cs": "两个片选接反", "sio": "PSRAM 的两根数据线接反", "uart": "控制台的收和发接反", "ground": "VGA 插座的一只地没有接", "ps2": "键盘的时钟和数据接反",
         "lamp": "绿灯和蓝灯接反", "button": "左键和右键接反", "red": "显示器的红和绿接反", "dim": "两根低位的颜色线接反", "miso": "烧写器读错了线"}


@gen("computer_wiring")
def wiring(pg, pos, kw, cap):
    rows = []
    for name, secs, said in re.findall(r"^抓住\s+g1_board__(\w+)\s+board\S*(?:\s+\S+)*?\s+(\d+) s\s+(.*)$", rec("wiring.txt"), re.M):
        if name not in WIRES:
            raise GenError(f"wiring.txt 里的 {name} 没有说明")
        said = re.sub(r"^(tb_board|psram|flash)：", "", said.strip()).replace("usb_uart：", "USB 那头的电脑：")
        rows.append([WIRES[name], escape(said[:90])])
    if len(rows) != len(WIRES):
        raise GenError(f"wiring.txt 里只读出 {len(rows)} 行，应当有 {len(WIRES)} 行")
    return table(["接错的地方", "仿真停在哪里，说了什么"], rows)
