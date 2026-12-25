"""这样写，得到什么：把每一种写法综合到三个系列的 FPGA 上，数一数各用了什么。

    python3 table.py                 全部（第一次要一两分钟，结果存在 build/，以后只重做改过的）
    python3 table.py ram mul         只要文件名里带 ram 或 mul 的几行
    python3 table.py --fn            同一类函数，输入从 4 个加到 8 个，另加一种用 6 输入查找表的 FPGA
    python3 table.py --json          给别的程序用

每一栏：LUT 查找表 · 进位（几位） · FF 触发器 · LUTRAM · 块RAM · DSP。选择器（把几个 LUT 拼大的）不单列。
"""
import hashlib
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BUILD = Path("build")
FLOW = {"iCE40": "synth_ice40 -device u -dsp", "ECP5": "synth_ecp5", "Gowin": "synth_gowin -family gw2a", "Artix-7": "synth_xilinx -family xc7"}
# 单元的名字 → 归到哪一栏，一个算几个
CELL = [(r"SB_LUT4|LUT[1-6]", "LUT", 1), (r"SB_CARRY|ALU", "进位", 1), (r"CCU2C", "进位", 2), (r"CARRY4", "进位", 4), (r"SB_DFF\w*|TRELLIS_FF|DFF\w*|FD[RSCP]E", "FF", 1),
        (r"TRELLIS_DPR16X4|RAM16\w+|RAM64\w+|RAM32\w+|SRL\w+", "LUTRAM", 1), (r"SB_RAM40_4K\w*|DP16KD|PDPW16KD|DPX?9?B|SDPX?9?B|SPX?9?|pROMX?9?|RAMB\d+E1", "块RAM", 1),
        (r"SB_MAC16|MULT\d+X\d+D?|MULTALU\w+|DSP48E1", "DSP", 1)]
COLS = ["LUT", "进位", "FF", "LUTRAM", "块RAM", "DSP"]

# (组名, [(写法, 文件, 参数)])
ROWS = [
    ("延迟 64 个周期，8 位", [("64 级触发器", "delay_ff", ""), ("RAM 加一个转圈的指针", "delay_ring", "")]),
    ("选择", [("32 选 1，8 位", "mux32", "")]),
    ("查表，256 × 8", [("异步读", "rom_comb", ""), ("同步读", "rom_sync", ""), ("同步读，点名要块 RAM", "rom_block", ""), ("同步读，深度加到 1024", "rom_sync", "-set DEPTH 1024")]),
    ("RAM，一写一读", [("64 × 8，异步读", "ram_async", ""), ("1024 × 32，同步读", "ram_old", ""), ("　同上，撞上时给 x", "ram_x", ""), ("　同上，属性 no_rw_check", "ram_norw", ""),
                      ("　再加字节写使能", "ram_be", ""), ("　再加第二个读口", "ram_2r", ""), ("　读出的寄存器带异步复位", "ram_arst", ""),
                      ("　宽度加到 33", "ram_x", "-set WIDTH 33"), ("　深度加到 1025", "ram_x", "-set DEPTH 1025")]),
    ("乘除", [("16 × 16", "mul", ""), ("19 × 19", "mul", "-set W 19"), ("16 × 16，前后各一级寄存器", "mul_reg", ""), ("　同上，寄存器带同步复位", "mul_rst", ""),
              ("16 × 16 再累加", "mac", ""), ("乘以常数 10", "mul10", ""), ("写成 8a + 2a", "mul10_add", ""), ("16 位除法 a / b", "div", "")]),
    ("计数与比较，32 位", [("计数器", "cnt32", ""), ("LFSR", "lfsr32", ""), ("a == b", "eq32", ""), ("a < b", "lt32", "")]),
]


def measure(file: str, params: str, family: str) -> dict:
    """综合一次，返回 {栏: 个数}；源文件、参数、命令都没有变就用上次的结果。"""
    src = Path(f"{file}.sv")
    key = hashlib.sha256((src.read_text(encoding="utf-8") + params + FLOW[family] + repr(CELL)).encode()).hexdigest()[:16]
    slot = BUILD / f"{file}{re.sub(r'[^0-9A-Z]', '', params.upper().replace('-SET', ''))}_{family}.json"
    if slot.exists():
        old = json.loads(slot.read_text(encoding="utf-8"))
        if old["key"] == key:
            return old["use"]
    stat = slot.with_suffix(".stat")
    script = f"read_verilog -sv {src}; " + (f"chparam {params} {file}; " if params else "") + f"{FLOW[family]} -top {file}; tee -q -o {stat} stat -json"
    p = subprocess.run(["yosys", "-q", "-p", script], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if p.returncode:
        sys.exit(f"{file} {params} 综合到 {family} 失败：\n{p.stdout[-1500:]}")
    use: dict[str, int] = {}
    for name, n in json.loads(stat.read_text(encoding="utf-8"))["design"]["num_cells_by_type"].items():
        for rx, col, each in CELL:
            if re.fullmatch(rx, name):
                use[col] = use.get(col, 0) + n * each
                break
        else:
            if not re.fullmatch(r"MUX2_LUT\d|PFUMX|L6MUX21|MUXF[78]|INV|[IO]BUF\w*|BUFG|GND|VCC|\$scopeinfo", name):
                sys.exit(f"{file} 综合到 {family} 之后有一种没有归类的单元：{name}")
    slot.write_text(json.dumps({"key": key, "use": use}, ensure_ascii=False), encoding="utf-8")
    return use


def show(use: dict) -> str:
    return "  ".join(f"{use[c]} {c}" for c in COLS if use.get(c)) or "0"


def pad(s: str, n: int) -> str:
    return s + " " * max(1, n - sum(2 if ord(c) > 0x2e80 else 1 for c in s))


def main() -> int:
    BUILD.mkdir(exist_ok=True)
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--fn" in sys.argv:
        jobs = [("fn", f"-set N {n}", f) for n in range(4, 9) for f in FLOW]
        with ThreadPoolExecutor(3) as pool:
            res = dict(zip(jobs, pool.map(lambda j: measure(*j), jobs)))
        if "--json" in sys.argv:
            print(json.dumps({f: [res["fn", f"-set N {n}", f].get("LUT", 0) for n in range(4, 9)] for f in FLOW}, ensure_ascii=False))
            return 0
        print(pad("输入个数", 12) + "".join(pad(f, 12) for f in FLOW))
        for n in range(4, 9):
            print(pad(f"{n}", 12) + "".join(pad(show(res["fn", f"-set N {n}", f]), 12) for f in FLOW))
        return 0
    fams = [f for f in FLOW if f != "Artix-7"]
    rows = [(g, t, f, p) for g, rs in ROWS for t, f, p in rs if not args or any(a in f for a in args)]
    if not rows:
        sys.exit(f"没有名字里带 {' '.join(args)} 的文件")
    jobs = [(f, p, fam) for _, _, f, p in rows for fam in fams]
    with ThreadPoolExecutor(3) as pool:
        res = dict(zip(jobs, pool.map(lambda j: measure(*j), jobs)))
    if "--json" in sys.argv:
        print(json.dumps([{"group": g, "text": t.strip("　"), "sub": t.startswith("　"), "file": f, "params": p, "use": {fam: res[f, p, fam] for fam in fams}} for g, t, f, p in rows], ensure_ascii=False))
        return 0
    print(pad("", 34) + "".join(pad(f, 34) for f in fams).rstrip())
    last = ""
    for g, t, f, p in rows:
        if g != last:
            print(f"{g}")
            last = g
        print(pad(f"  {t}", 34) + "".join(pad(show(res[f, p, fam]), 34) for fam in fams).rstrip())
    return 0


if __name__ == "__main__":
    sys.exit(main())
