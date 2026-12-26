#!/usr/bin/env python3
"""给整块板通电：KiCad 的网表变成 SystemVerilog，每个器件换成它的模型，开机。不需要 KiCad。

    boot.py                     第一次通电，一步一步来（tb/tb_first.sv），一两分钟
    boot.py --swap U2.2 U2.5    故意把两只引脚的线接反
    boot.py --without R18       漏焊一个器件
    boot.py --cut U6.3          一只引脚没有焊上
    boot.py --chip c            座子里换成我们自己的芯片（变体 C），板子一根线也不改；慢五六倍
    boot.py --full              完整的剧情：每一只引脚都用一遍（computer/tb/tb_board.sv），约四分钟
    boot.py --net-only          只写出 build/sim/g1_board.sv

网表用 build/ 里刚做的，没有就用 out/ 里的。flash 和存储卡的内容由 computer/ 现做，要有 RISC-V 编译器
（tools/setup.py --riscv）。
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE.parent / "flow"), str(ROOT / "tools")]
import to_sv  # noqa: E402
from env import riscv_prefix, tool_env  # noqa: E402
from lib import board  # noqa: E402

IMAGES = HERE / "build" / "images"                     # flash 和存储卡的内容，几次开机共用


def ready() -> bool:
    """flash 里的程序要现编译。没有编译器就说一句，不算出错。"""
    if riscv_prefix():
        return True
    print("没有找到 RISC-V 编译器，不通电；运行 python3 tools/setup.py --riscv 安装")
    return False


def short(p) -> str:
    """从课程文件夹写起的路径：仿真器报错时会打印它，不用带上你电脑里前面那一长串。"""
    return str(p.relative_to(ROOT)) if isinstance(p, Path) and ROOT in p.parents else str(p)


def make(folder: Path, *what) -> tuple[int, str]:
    """在 computer/ 里做一样东西，结果放在我们自己的 build/ 里。-i：vvp 打印一行就送出来一行。"""
    cmd = ["make", "-s", "-C", str(ROOT / "computer"), f"B={folder}", "VVP=vvp -i", *map(str, what)]
    p = subprocess.run(cmd, env=tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT)
    return p.returncode, p.stdout.decode("utf-8", "replace")


def design(chip: str) -> list[Path]:
    """座子里的那颗芯片：f 是 FPGA 的模型加上我们的设计，c 是自己的芯片，已经写成一个文件。"""
    if chip == "c":
        return [IMAGES / "g1c_sg48.v"]
    rows = (ROOT / "computer/rtl/g1_f.f").read_text(encoding="utf-8").splitlines()
    files = [ROOT / t.strip() for t in rows if t.strip() and not t.strip().startswith("//")]
    return [*files, ROOT / "computer/rtl/g1_fpga.sv", to_sv.PARTS / "ice40up5k_sg48.sv"]


def run(cmd: list, log: Path, show: bool) -> tuple[int, str]:
    """运行，输出一边写进 log，show 的时候也打印出来。"""
    p = subprocess.Popen(list(map(short, cmd)), cwd=ROOT, env=tool_env(), stdin=subprocess.DEVNULL,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    text = b""
    with open(log, "ab", buffering=0) as f:            # 不缓冲：想知道走到哪一步，随时可以打开 log 看
        for piece in iter(lambda: p.stdout.read1(65536), b""):
            text += piece
            f.write(piece)
            if show:
                sys.stdout.buffer.write(piece)
                sys.stdout.flush()
    return p.wait(), text.decode("utf-8", "replace")


def first(sv: Path, chip: str, plus: list[str], show: bool) -> tuple[int, str]:
    """短的剧情。"""
    flash, card, burn = (IMAGES / n for n in ("flash.hex", "card.hex", "snake.img"))
    rc, text = make(IMAGES, flash, card, burn, *([IMAGES / "g1c_sg48.v"] if chip == "c" else []))
    if rc:
        return rc, text
    parts = [f for f in to_sv.model_files() if f.name != "ice40up5k_sg48.sv"]
    log, vvp = sv.with_name(f"first_{chip}.log"), sv.with_name(f"first_{chip}.vvp")
    log.write_bytes(b"")
    rc, text = run(["iverilog", "-g2012", "-s", "tb_first", "-o", vvp, *design(chip), *parts, sv,
                    HERE / "tb/tb_first.sv"], log, False)
    if rc:
        return rc, "\n".join(t for t in text.splitlines() if "sorry:" not in t)
    own = ["+own"] if chip == "c" else []
    return run(["vvp", "-i", "-n", vvp, f"+flash={short(flash)}", f"+sdcard={short(card)}",
                f"+burn={short(burn)}", *own, *plus], log, show)


def where(text: str) -> str:
    """停在哪一步，那一步用到哪些器件。"""
    steps = re.findall(r"第 (\d+) 步  (.*?)（(.*?)）", text)
    if not steps:
        return "还没有走到第 1 步"
    return f"停在第 {steps[-1][0]} 步：{steps[-1][1]}。先看 {steps[-1][2]}"


def boot(swap=(), without=(), cut=(), chip="f", full=False, plus=("+quick",), folder="sim",
         show=False) -> tuple[int, str]:
    """返回 (退出码, 打印的字)。中间文件都在 build/<folder>/ 里，computer/ 里什么也不写。"""
    sv = write(swap, without, cut, folder)
    if not full:
        return first(sv, chip, list(plus), show)
    files = " ".join(map(short, (sv, *to_sv.board_files())))
    rc, text = make(sv.parent / "computer", "board", f"CHIP={chip}", f"NET={files}",
                    f"PLUS={' '.join(plus)}")
    sv.with_name(f"full_{chip}.log").write_text(text, encoding="utf-8")
    return rc, text


def write(swap=(), without=(), cut=(), folder="sim") -> Path:
    """网表 -> build/<folder>/g1_board.sv"""
    b = board.load(str(HERE / "g1.py"))
    net = next(f for f in (b.BUILD / "g1.net", b.OUT / "g1.net") if f.exists())
    sv = b.BUILD / folder / "g1_board.sv"
    sv.parent.mkdir(parents=True, exist_ok=True)
    sv.write_text(b.to_sv(net, swap, without, cut), encoding="utf-8")
    return sv


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--swap", nargs=2, action="append", default=[], metavar=("引脚", "引脚"))
    ap.add_argument("--without", nargs="+", default=[], metavar="位号")
    ap.add_argument("--cut", nargs="+", default=[], metavar="引脚")
    ap.add_argument("--chip", choices="fc", default="f")
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--plus", nargs="*", default=["+quick"], help="给仿真的参数，见测试台的开头")
    ap.add_argument("--net-only", action="store_true")
    a = ap.parse_args()
    if a.net_only:
        print(board.show(write(a.swap, a.without, a.cut)))
        return 0
    if not ready():
        return 0
    rc, text = boot(a.swap, a.without, a.cut, a.chip, a.full, a.plus, show=True)
    if a.full or "第 1 步" not in text:                # 短的剧情已经一边跑一边打印了
        print(text)
    if rc and not a.full:
        print("\n" + where(text))
    return rc


if __name__ == "__main__":
    sys.exit(main())
