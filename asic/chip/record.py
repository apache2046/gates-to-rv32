"""把要跑十几分钟、还要装工艺库的那些结果录下来，存进 rec/：没有装库的人也能看，网页上引用的就是它们。只用标准库。

    python3 record.py                    录了哪些，各是哪天录的，和现在的源文件还对不对得上
    python3 record.py show hello         打印录下来的一份
    python3 record.py hello breaks       重新录这几份（要先跑完对应的 make hello、make sram ……）；all 是全部
    python3 record.py check              有一份对不上就退出码 1；小电脑的只提醒一声：重做它要几个小时，已经做好的版图和录的时候的 RTL 是一对

每一份两个文件：rec/名字.txt 是那条命令的输出，rec/名字.json 记着命令、日期、用了多久，和当时每个源文件的指纹。
指纹不算注释和空白：只改注释，不算改动。
"""
from __future__ import annotations

import ast
import datetime
import hashlib
import io
import json
import re
import subprocess
import sys
import time
import tokenize
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REC = HERE / "rec"
FLOW = ["chip.yaml", "chip.sdc", "signoff.sdc", "pdn.tcl", "gen/chip_top.sv", "gen/ring.yaml", "gen/ring.csv", "pcell.py", "finish.py", "drc.py", "extra.py", "plugin/**/*.py"]
RAM = ["rtl/ram.sv", "rtl/mem_1rw.sv"]
KL = [sys.executable, "-B", "chip.py", "tool", "python"]
CHIP = [sys.executable, "-B", "chip.py"]


def layout(design: str) -> str:
    """填充过的版图：带号最大的那一步 chip-filler。"""
    runs = sorted((HERE / "build" / design / "run").glob("*-chip-filler/chip_top.gds"), key=lambda p: int(p.parent.name.split("-")[0]))
    return str(runs[-1].relative_to(HERE)) if runs else f"build/{design}/run/final/gds/chip_top.gds"


def computer() -> list[str]:
    """小电脑用到的源文件：g1_c.f 里列的那些，加上顶层点名的三份 ROM 内容。头两个存储器模块换成了 SRAM 宏，不算。"""
    rtl = ROOT / "computer" / "rtl"
    names = [t.split("//")[0].strip() for t in (rtl / "g1_c.f").read_text(encoding="utf-8").splitlines()]
    roms = re.findall(r'"(computer/rtl/[^"]+)"', (rtl / "g1_chip.sv").read_text(encoding="utf-8"))
    return ["../../" + n for n in ["computer/rtl/g1_c.f", *names, *roms] if n and not n.endswith(("/ram.sv", "/mem_1rw.sv"))]


def of(design: str) -> list[str]:
    more = {"hello": [], "sram": RAM, "computer": [*RAM, *computer()]}[design]
    return [*FLOW, f"designs/{design}/*", *more]


# 名字: (说明, 一条或者几条命令, 依赖哪些文件)。命令写成函数，因为版图在哪一步的目录里要到时候才知道
RUNS = {}
for d, zh in (("hello", "第一颗芯片"), ("sram", "带两块 SRAM 宏的芯片"), ("computer", "小电脑的芯片")):
    RUNS[d] = (f"{zh}：成绩单", lambda d=d: [[*CHIP, "report", d]], [*of(d), "report.py"])
    RUNS[f"{d}_steps"] = (f"{zh}：每一步用了多久", lambda d=d: [[*CHIP, "steps", d]], of(d))
    RUNS[f"{d}_net"] = (f"{zh}：布完线的网表，从引脚外面仿真", lambda d=d: [[*CHIP, "sim", d, "--net"]], [*of(d), f"tb/tb_{d}.sv", "tb/flops.v"])
    RUNS[f"{d}_taps"] = (f"{zh}：晶体管离抽头有多远", lambda d=d: [[*KL, "taps.py", layout(d)]], [*of(d), "taps.py"])
    RUNS[f"{d}_slow"] = (f"{zh}：最慢的两条路，时间花在哪里", lambda d=d: [[sys.executable, "-B", "slow.py", d]], [*of(d), "slow.py"])
    RUNS[f"{d}_extra"] = (f"{zh}：IHP 的额外规则", lambda d=d: [[*KL, "extra.py", layout(d)]], of(d))
    RUNS[f"{d}_power"] = (f"{zh}：约束里少写一句，功耗报告差多少", lambda d=d: [[sys.executable, "-B", "flop_power.py", "chip", d]], [*of(d), "flop_power.py"])
RUNS["breaks"] = ("故意弄坏十一处，哪一处被谁抓住", lambda: [[*KL, "breaks.py"]], [*of("hello"), *RAM, "report.py", "breaks.py", "chip.py", "tb/tb_ram.sv"])
RUNS["ant"] = ("天线规则查两遍，三块小版图", lambda: [[*KL, "ant.py"]], ["ant.py", "drc.py"])
RUNS["pnp"] = ("IHP 量过的 PNP，放大倍数是多少", lambda: [[sys.executable, "-B", "latch.py", "gain"]], ["latch.py"])
RUNS["selftest"] = ("查规则、查密度的脚本，先做一遍 IHP 的考题", lambda: [[*KL, "drc.py", "--selftest"], [*KL, "finish.py", "selftest"]], ["drc.py", "finish.py"])


def bare(path: Path) -> bytes:
    """去掉注释和空白。"""
    text = path.read_text(encoding="utf-8", errors="replace")
    if path.suffix in (".sv", ".v"):
        text = re.sub(r"/\*.*?\*/|//[^\n]*", " ", text, flags=re.S)
    elif path.suffix == ".py":
        return python(text)
    elif path.suffix in (".yaml", ".tcl", ".sdc"):
        text = re.sub(r"(^|\s;?)#[^\n]*", " ", text)
    return " ".join(text.split()).encode()


def python(text: str) -> bytes:
    """Python 源文件：去掉注释和说明文字，别的都算。三引号里的 Tcl、Verilog 是程序的一部分，改了就要重录；只有单独成一句的字符串才是说明文字。
    只按位置删，不看 Python 怎样切分源码：各个版本切得不一样，指纹却要一样。"""
    rows = [x.encode() for x in text.split("\n")]
    cut = [(n.lineno, n.col_offset, n.end_lineno, n.end_col_offset) for n in ast.walk(ast.parse(text)) if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str)]
    lines = text.split("\n")
    for t in tokenize.generate_tokens(io.StringIO(text).readline):
        if t.type == tokenize.COMMENT:
            line, col = t.start
            cut.append((line, len(lines[line - 1][:col].encode()), line, len(rows[line - 1])))
    for a, x, b, y in sorted(cut, reverse=True):
        rows[a - 1:b] = [rows[a - 1][:x] + rows[b - 1][y:]]
    return b"\n".join(r.rstrip() for r in rows if r.strip())


def prints(name: str) -> dict[str, str]:
    out = {}
    for pat in RUNS[name][2]:
        for p in [HERE / pat] if ".." in pat else sorted(HERE.glob(pat)):
            if p.is_file() and "__pycache__" not in p.parts and "build" not in p.resolve().relative_to(ROOT).parts:
                out[str(p.resolve().relative_to(ROOT))] = hashlib.sha256(bare(p)).hexdigest()[:16]
    return out


def changed(name: str) -> list[str]:
    """录了以后改过的文件。"""
    old, now = json.loads((REC / f"{name}.json").read_text(encoding="utf-8"))["inputs"], prints(name)
    return [k for k in sorted({*old, *now}) if old.get(k) != now.get(k)]


def record(name: str) -> bool:
    note, cmds, _ = RUNS[name]
    t0, text, before = time.time(), "", prints(name)
    print(f"── 录 {name}：{note}", flush=True)
    for cmd in cmds():
        p = subprocess.run(cmd, cwd=HERE, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        text += p.stdout.decode("utf-8", "replace")
        if p.returncode:
            print(text + f"FAIL  {name}：退出码 {p.returncode}，没有存")
            return False
    text = re.sub(r"^%OL_METRIC.*\n", "", text, flags=re.M).replace(str(ROOT) + "/", "")
    REC.mkdir(exist_ok=True)
    (REC / f"{name}.txt").write_text(text, encoding="utf-8")
    info = {"note": note, "date": datetime.date.today().isoformat(), "seconds": round(time.time() - t0, 1), "inputs": before}
    (REC / f"{name}.json").write_text(json.dumps(info, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(text.rstrip() + f"\n存好了：rec/{name}.txt，{time.time() - t0:.0f} 秒")
    return True


def state(name: str) -> tuple[bool, str]:
    info, bad = json.loads((REC / f"{name}.json").read_text(encoding="utf-8")), changed(name)
    say = "录了以后，源文件没有改过" if not bad else "过期了，录了以后改过 " + "、".join(Path(b).name for b in bad[:4]) + (" 等" if len(bad) > 4 else "")
    return not bad, f"{info['date']} 录，{say}"


def main(args: list[str]) -> int:
    have = [n for n in RUNS if (REC / f"{n}.txt").exists()]
    if args[:1] == ["show"] and len(args) == 2:
        if args[1] not in have:
            sys.exit(f"没有录过 {args[1]}。有的是：" + "、".join(have))
        print(f"（{RUNS[args[1]][0]}，{state(args[1])[1]}）")
        print((REC / f"{args[1]}.txt").read_text(encoding="utf-8").rstrip())
        return 0
    if not args or args == ["check"]:
        rows = {n: state(n) for n in have}
        for n, (ok, say) in rows.items():
            print(f"  {'ok  ' if ok else '过期'}  {n:<16}{say}")
        old = [n for n, (ok, _) in rows.items() if not ok]
        bad = [n for n in old if not n.startswith("computer")]
        if len(old) > len(bad):
            print("  注意：小电脑的有几份过期了，不算错。改的要是 RTL 或者流程的设置，得重新运行 make chip D=computer，两个多小时；网页上写着各是哪天录的")
        print(f"FAIL  {len(bad)} 份过期了：重新跑对应的芯片，再运行 python3 record.py {' '.join(bad)}" if bad else f"PASS  {len(rows) - len(old)} 份录下来的结果和现在的源文件对得上")
        return 1 if bad and args else 0
    names = list(RUNS) if args == ["all"] else args
    if any(n not in RUNS for n in names):
        sys.exit(__doc__ + "\n可以录的：" + " ".join(RUNS))
    return 0 if all([record(n) for n in names]) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
