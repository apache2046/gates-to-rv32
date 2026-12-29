"""查单元：设计规则（Magic），版图和网表是不是同一个电路（Magic 提取，Netgen 比对），和库里的单元挨在一起会不会犯规。

    from verify import drc, lvs, neighbours
    drc(gds 文件, 单元名)                →（几处, [原因]）
    lvs(gds 文件, 网表文件, 单元名)       →（一致不一致, 说明）
    neighbours(gds, {单元: 几格})        把每个单元和自己、和库里的几种单元摆成五行，左右翻、上下翻都有，整块再查一遍 → (几处, [原因], 摆好的文件)

Magic 读 GDS 时不看 npc 这一层，所以每一样都要用 klay.py 再查一遍。

单元要用课程自己装的版图工具（python3 tools/setup.py --gds）。工作文件都在 build/verify/。
"""
from __future__ import annotations

import random
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
import pnr  # noqa: E402
from gds import native_env  # noqa: E402
from stick import ROW, SITE  # noqa: E402
import views  # noqa: E402

WORK = HERE / "build" / "verify"
TAPS = r"\((nwell\.4|LU\.\d)\)"                       # 阱接触由每隔 13 µm 一个的 tap 单元负责，单看一个单元时这几条总是报，不算；整块电路里照查


def ref_gds() -> Path:
    return pnr.ref() / "gds" / "sky130_fd_sc_hd.gds"


def tool(cmd: list[str], d: Path, log: str, limit: int = 1200) -> str:
    env = native_env(1) | {"PDK_ROOT": str(pnr.pdk().parent), "PDK": "sky130A"}
    with open(d / log, "w", encoding="utf-8") as f:
        subprocess.run(cmd, cwd=d, env=env, stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, timeout=limit)
    return (d / log).read_text(encoding="utf-8", errors="replace")


def magic(d: Path, name: str, text: str) -> str:
    d.mkdir(parents=True, exist_ok=True)
    for old in [*d.glob("*.ext"), *d.glob("*.spice"), *d.glob("*.mag")]:              # Magic 看时间戳决定要不要重新提取，我们写的 GDS 时间戳都一样：不删掉旧的，它就拿上一版的结果来比
        old.unlink()
    (d / f"{name}.tcl").write_text("crashbackups disable\nlocking disable\n" + text + "\nquit -noprompt\n", encoding="utf-8")
    return tool(["magic", "-dnull", "-noconsole", "-rcfile", str(pnr.pdk() / "libs.tech/magic/sky130A.magicrc"), f"{name}.tcl"], d, f"{name}.log")


def drc(gds: Path, top: str, more: list[Path] = (), where: bool = False) -> tuple[int, list[str]]:
    d = WORK / top
    reads = "\n".join(f"gds read {g}" for g in [*more, gds])
    log = magic(d, "drc", f"""gds noduplicates true
gds maskhints true
{reads}
load {top}
select top cell
expand
drc euclidean on
drc style drc(full)
drc check
drc catchup
set n 0
foreach {{why boxes}} [drc listall why] {{ puts "WHY [llength $boxes] $why @ [lrange $boxes 0 3]"; incr n [llength $boxes] }}
puts "DRCCOUNT $n" """)
    n = re.search(r"DRCCOUNT (\d+)", log)
    if not n:
        raise RuntimeError(f"Magic 没有跑完：{d / 'drc.log'}")
    why = [w for w in re.findall(r"^WHY (.*)", log, re.M) if not re.search(TAPS, w)]
    return sum(int(w.split()[0]) for w in why), why if where else [w.split(" @ ")[0] for w in why]


def lvs(gds: Path, spice: Path, top: str) -> tuple[bool, str]:
    d = WORK / top
    magic(d, "extract", f"""gds noduplicates true
gds read {gds}
load {top}
extract do local
extract no capacitance
extract no coupling
extract no resistance
extract no adjust
extract
ext2spice lvs
ext2spice -o {top}.got.spice {top}.ext""")
    (d / "lvs.tcl").write_text(f'lvs "{top}.got.spice {top}" "{spice} {top}" {pnr.pdk() / "libs.tech/netgen/sky130A_setup.tcl"} lvs.rpt\nquit\n', encoding="utf-8")
    (d / "lvs.rpt").unlink(missing_ok=True)
    tool(["netgen", "-noconsole", "-batch", "source", "lvs.tcl"], d, "netgen.log")
    rpt = (d / "lvs.rpt").read_text(encoding="utf-8", errors="replace") if (d / "lvs.rpt").exists() else ""
    k = re.search(r"Number of devices: (\d+).*?\|Number of devices: (\d+)", rpt)
    n = re.search(r"Number of nets: (\d+).*?\|Number of nets: (\d+)", rpt)
    ok = "Circuits match uniquely" in rpt and "Cell pin lists are equivalent" in rpt
    return ok, f"器件 {k[1]} 对 {k[2]}，线 {n[1]} 对 {n[2]}" if k and n else "没有比成"


def neighbours(gds: Path, sites: dict[str, int], seed: int = 1, sites_row: int = 200) -> tuple[int, list[str], Path]:
    """五行，每行随机混放：自己的单元、库里的单元，R0 / MY（偶数行）和 MX / R180（奇数行）。"""
    r = random.Random(seed)
    lib = {f"sky130_fd_sc_hd__{n}": w for n, w in (("inv_1", 3), ("nand2_1", 3), ("dfxtp_1", 16), ("fa_1", 16), ("nor2_1", 3), ("a21oi_1", 4), ("dlxtp_1", 12), ("tapvpwrvgnd_1", 1), ("fill_1", 1), ("mux2_1", 9),
                                                     ("buf_1", 3), ("clkbuf_4", 6), ("ebufn_1", 8))}
    body = b""
    for row in range(5):
        x = 0
        while x < sites_row:
            name, w = r.choice(list(sites.items()) * 3 + list(lib.items()))
            body += views._ref(name, x * SITE, row * ROW, r.choice(("R0", "MY") if row % 2 == 0 else ("MX", "R180")), w * SITE)
            x += w
    d = WORK / "together"
    d.mkdir(parents=True, exist_ok=True)
    f = d / f"mix{seed}.gds"
    f.write_bytes(views.gds_file({f"mix{seed}": body}))
    return (*drc(f, f"mix{seed}", [ref_gds(), gds], where=True), f)
