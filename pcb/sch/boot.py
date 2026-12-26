"""给整块板通电。原理图导出的网表 -> SystemVerilog 的顶层，每个器件换成它的模型 -> 仿真。不需要 KiCad。

    python3 boot.py                          插上 USB，等 240 ms，灯亮没有（QUICK 不等那么久：--quick）
    python3 boot.py --swap U2.2 U2.5         两只引脚的线接反了
    python3 boot.py --without U7 R19         这几个器件漏焊了
    python3 boot.py --edit R50=10k           换一个值；--edit R7.1=+5V 把一只脚改接到别的网络
    python3 boot.py --flip                   USB-C 的插头翻过来插
    python3 boot.py --net ex/repair.txt      换一份网表，纯文字的也行
网表怎样变成 SystemVerilog，在 ../flow/lib/net2sv.py；器件的模型在 ../../computer/sim/parts/、../g1/models/ 和 ../flow/models/。
"""
import argparse
import re
import subprocess
import sys

from net import G1, HERE, load

ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE.parent / "g1"), str(HERE.parent / "flow")]
import to_sv as g1  # noqa: E402  G1 的器件各用哪个模型，记在这里
from lib import net2sv  # noqa: E402


def kicad(b):
    """把一块板写成 KiCad 网表的样子，只写 net2sv 要读的那几项。空着的脚，KiCad 也给它一个网络名。"""
    quote = lambda s: '"' + str(s).replace('"', "'") + '"'                                 # noqa: E731
    parts = [f"(comp (ref {quote(p.ref)}) (value {quote(p.value)}) (footprint \"\") "
             f"(libsource (lib \"x\") (part {quote('LED' if p.kind == 'D' and len(p.pins) == 2 else p.kind)})) (tstamps {quote(p.ref)}))"
             for p in b.parts.values()]
    nets = {name: list(ends) for name, ends in b.nets.items()}
    for p in b.parts.values():
        nets.update({f"unconnected-({p.ref}-{n})": [(p.ref, n)] for n, net in p.pins.items() if not net})
    rows = [f"(net (code {quote(k)}) (name {quote(name)}) " + " ".join(f"(node (ref {quote(r)}) (pin {quote(n)}))" for r, n in ends) + ")"
            for k, (name, ends) in enumerate(nets.items())]
    return "(export (version \"E\")\n(components\n" + "\n".join(parts) + ")\n(libparts)\n(nets\n" + "\n".join(rows) + "))\n"


def tidy(text):
    """仿真器打印的字里，去掉无关的提示和文件路径；时间一律写成毫秒。"""
    rows = [t for t in text.splitlines() if not re.search(r"sorry: constant selects|Not enough words|VCD info|^\s+Time: \d+ +Scope|^FATAL: \S+ \w+$", t)]
    text = "\n".join(re.sub(r"^FATAL: \S+ ", "", t) for t in rows)
    return re.sub(r"([\d.]+) ns，", lambda m: f"{float(m[1]) / 1e6:.2f} ms，", text)


def simulate(b, flip=False, quick=False, wave=False, folder="boot"):
    """返回 (退出码, 打印的字)。中间文件都在 build/<folder>/ 里。"""
    out = HERE / "build" / folder
    out.mkdir(parents=True, exist_ok=True)
    (out / "board.net").write_text(kicad(b), encoding="utf-8")
    (out / "flash.hex").write_text("ff0000ff\n7e99aa7e\n", encoding="utf-8")                  # 位流的头 8 个字节，四个一组，低的在后
    # flash 只要 4 KiB，FPGA 只配置一次，串口别在屏幕上回显；别的模型照旧
    use = {**g1.MODELS, "ICE40UP5K-SG48I": "ice40up5k_sg48 #(.ROUNDS(1))",
           "W25Q128JVSIQ": "flash_w25q128 #(.WORDS(1024))", "FT2232HL": "ft2232hl #(.SHOW(1'b0))"}
    mine = [HERE / "probe.sv", HERE / "tb_boot.sv"]
    sv = net2sv.generate(out / "board.net", "g1_board", [*g1.model_files(), *mine], use, labels={"J1": g1.USB}, special=g1.colors)
    (out / "board.sv").write_text(sv, encoding="utf-8")
    files = [out / "board.sv", *g1.model_files(), *mine]
    flags = [f"-DHAS_{r}" for r in ("J2", "U4") if r in b.parts]
    for cmd in (["iverilog", "-g2012", *flags, "-s", "tb_boot", "-o", str(out / "boot.vvp"), *map(str, files)],
                ["vvp", "-n", str(out / "boot.vvp"), f"+flash={out / 'flash.hex'}", *["+flip"] * flip, *["+quick"] * quick, *["+wave"] * wave]):
        p = subprocess.run(cmd, cwd=HERE, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        text = tidy(p.stdout.decode("utf-8", "replace"))
        if p.returncode:
            break
    return p.returncode or int("PASS" not in text), text


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--net", default=G1)
    for name in ("--without", "--swap", "--cut", "--edit"):
        ap.add_argument(name, nargs="+", default=[])
    ap.add_argument("--flip", action="store_true")
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--wave", action="store_true", help="把波形写到 build/boot.vcd")
    a = ap.parse_args()
    rc, text = simulate(load(a.net).changed(without=a.without, swap=a.swap, cut=a.cut, edit=a.edit), a.flip, a.quick, a.wave)
    print(text)
    sys.exit(rc)


if __name__ == "__main__":
    main()
