"""从版图提取带寄生电容的网表，给 ngspice 用。自己画的单元和库里的单元走同一条路，量出来的数才能互相比。

    python3 extract.py dlxtp_1            打印库里一个单元提取出来的网表
    text, ports = netlist("名字")          名字可以是自己的单元（out/hand.gds 里的），也可以是库里的短名

Magic 认出每只管子和每两根线之间的电容。它不写 SA、SB（栅极到两边隔离槽的距离），这两个数会让 P 管的电流差两三成
（见“真实的晶体管：用 SPICE 量一个门”那一章的“差了三成”一节），所以这里照扩散区的图形自己量出来补上。
单元里面连线的电阻没有算：li1 一格约 13 Ω，单元里最长的一段也只有几百欧，和管子的几千欧比起来小。
"""
from __future__ import annotations

import contextlib
import fcntl
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "tools"))
import verify  # noqa: E402
import gds_read  # noqa: E402
from stick import merge_lines  # noqa: E402

OUT = HERE / "out"
CACHE = HERE / "build" / "pex"
FULL = "sky130_fd_sc_hd__"


def _rects(poly: list) -> list[tuple]:
    """横平竖直的多边形切成矩形。"""
    ys = sorted({y for _, y in poly})
    edges = [(a, b) for a, b in zip(poly, poly[1:] + poly[:1]) if a[0] == b[0]]
    out = []
    for y0, y1 in zip(ys, ys[1:]):
        xs = sorted(a[0] for a, b in edges if min(a[1], b[1]) <= y0 and max(a[1], b[1]) >= y1)
        out += [(x0, y0, x1, y1) for x0, x1 in zip(xs[::2], xs[1::2])]
    return out


def stress(gds: Path, cell: str, ext: str) -> dict[tuple, list[tuple]]:
    """每只管子的 SA、SB（µm）：{(型号, 栅极, 源漏, 宽): [(sa, sb) …]}"""
    g = gds_read.read_gds(gds)
    diff = merge_lines([r for layer, kind, pts, _ in gds_read.flatten(g, cell, {(65, 20)}) for r in _rects(pts)])
    out: dict[tuple, list] = {}
    for m in re.finditer(r'^device msubckt (\S+) (-?\d+) (-?\d+) \S+ \S+ l=(\d+) w=(\d+) "[^"]*" "([^"]*)" \S+ \S+ "([^"]*)" \S+ \S+ "([^"]*)"', ext, re.M):
        x, y, l, w = (int(m[k]) * 5 for k in (2, 3, 4, 5))
        lo = hi = x
        while True:                                                   # 沿着这一行往两边走，走到扩散区的尽头
            row = [r for r in diff if r[1] <= y + w // 2 <= r[3] and r[0] <= hi and r[2] >= lo]
            a, b = min(r[0] for r in row), max(r[2] for r in row)
            if (a, b) == (lo, hi):
                break
            lo, hi = a, b
        out.setdefault((m[1], m[6], frozenset((m[7], m[8])), w), []).append(((x - lo) / 1000, (hi - x - l) / 1000))
    return out


@contextlib.contextmanager
def alone(cell: str):
    """同一个单元同一时刻只提取一次。几个线程、几个进程一起来，会互相删掉对方的中间文件，或者读到写了一半的。"""
    CACHE.mkdir(parents=True, exist_ok=True)
    with open(CACHE / f"{cell}.lock", "w", encoding="utf-8") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def netlist(name: str, gds: Path | None = None, caps: bool = True) -> tuple[str, list[str]]:
    """→（网表文字，引脚次序）。子电路的名字就是单元的全名。"""
    mine = gds or OUT / "hand.gds"
    own = mine.exists() and name in gds_read.read_gds(mine).cells
    gds, cell = (mine, name) if own else (verify.ref_gds(), FULL + name.removeprefix(FULL))
    tag = hashlib.sha256((gds.read_bytes() if own else b"lib") + cell.encode() + Path(__file__).read_bytes()).hexdigest()[:12]
    f = CACHE / f"{cell}.{tag}.json"
    with alone(cell):
        if not f.exists():
            _pull(gds, cell, f)
    j = json.loads(f.read_text(encoding="utf-8"))
    text = j["text"] if caps else "\n".join(t for t in j["text"].split("\n") if not t.startswith("C"))
    return text + "\n", j["ports"]


def _pull(gds: Path, cell: str, f: Path) -> None:
    d = CACHE / cell
    verify.magic(d, "pex", f"gds noduplicates true\ngds read {gds}\nload {cell}\nselect top cell\nextract do local\nextract all\next2spice format ngspice\next2spice subcircuit top on\next2spice cthresh 0\n"
                           f"ext2spice scale off\next2spice -o pex.spice {cell}.ext")
    text = re.sub(r"\n\+", " ", (d / "pex.spice").read_text(encoding="utf-8"))
    sab = stress(gds, cell, (d / f"{cell}.ext").read_text(encoding="utf-8"))
    lines = []
    for t in text.splitlines():
        p = t.split()
        if t.startswith("X"):
            size = dict(x.split("=") for x in p[6:])
            sa, sb = sab[(p[5], p[2], frozenset((p[1], p[3])), round(float(size["w"].rstrip("u")) * (1000 if float(size["w"].rstrip("u")) < 100 else 1e-3)))].pop()
            model = p[5].replace("special_nfet_01v8", "nfet_01v8")          # 最窄的那种 N 管，公开的模型里没有单独的一份，用普通 N 管代替
            lines.append(" ".join([*p[:5], model, *(f"{k}={v}" for k, v in size.items()), f"sa={sa:.3f}", f"sb={sb:.3f}"]))
        elif t.startswith("C"):
            if float(p[3].rstrip("f")) > 0:
                lines.append(" ".join(p[:4]))
        elif t.startswith((".subckt", ".ends")):
            lines.append(t.split(";")[0])
    body = re.sub(r"[#%]", "_", "\n".join(lines))
    half = f.with_suffix(".part")
    half.write_text(json.dumps({"text": body, "ports": lines[0].split()[2:]}), encoding="utf-8")
    half.replace(f)


if __name__ == "__main__":
    for n in sys.argv[1:]:
        print(netlist(n)[0])
