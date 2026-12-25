"""看一眼你的芯片在屏幕上画了什么。把 RTL 编译成一个程序（Verilator），引脚上接一台假的显示器，存成图片。只用标准库。

    python3 tools/gds_vga.py asic/tiny/bounce                         第一幅画，存成 PNG
    python3 tools/gds_vga.py asic/tiny/bounce --ui 0E --frame 300     输入脚是 0E（十六进制）时的第 300 幅
    python3 tools/gds_vga.py asic/tiny/bounce --ui 00,01,02,03        几种输入各一幅，拼成一张
    python3 tools/gds_vga.py asic/tiny/bounce --ui 0E --movie 150     150 幅连成动画（每 --every 3 幅取一幅，长宽各减半）
    --out 文件     存到哪里，从教程的根目录算起；不写就放在 asic/gds/build/项目名/ 里

顶层模块照 Tiny Tapeout 的端口，画面从 uo_out 出来，接法是 Tiny VGA Pmod；时序是 640 × 480、每秒 60 幅。
"""
from __future__ import annotations

import os
import struct
import subprocess
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from env import LOCAL, ROOT  # noqa: E402
from gds_tt import BUILD, Project  # noqa: E402

W, H, HZ = 640, 480, 25_175_000
SHOULD = (800, 96, 800 * 525, 1600)                        # 一行、行同步、一幅、场同步各多少个周期


def build(pj: Project) -> Path:
    """把 RTL 和假显示器编译成一个程序。源文件没有变就不重新编译。"""
    d = BUILD / pj.name / "vga"
    exe, main = d / "monitor", ROOT / "asic" / "tiny" / "monitor.cpp"
    if exe.exists() and all(f.stat().st_mtime < exe.stat().st_mtime for f in [*pj.sources, main]):
        return exe
    d.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, PATH=os.pathsep.join([str(LOCAL / "oss-cad-suite" / "bin"), os.environ.get("PATH", "/usr/bin:/bin")]))
    env = {k: v for k, v in env.items() if k not in ("MAKEFLAGS", "MAKELEVEL")}
    r = subprocess.run(["verilator", "--cc", "--exe", "--build", "-O3", "-Wno-fatal", "-Wno-lint", "-Wno-style", "--x-initial", "unique", "--prefix", "Vtop", "--top-module", pj.top,
                        "-Mdir", str(d), "-o", str(exe), *map(str, pj.sources), str(main), "-CFLAGS", "-std=c++17 -O2"], env=env, capture_output=True, text=True)
    if r.returncode:
        sys.exit("编译不过：\n" + "\n".join((r.stdout + r.stderr).splitlines()[-25:]))
    return exe


def watch(pj: Project, ui: str, skip: int = 0, want: int = 1, every: int = 1) -> tuple[list[bytes], tuple[int, ...]]:
    """运行，返回画面（每个像素一个 0 – 63 的字节，红绿蓝各两位）和量到的四个时间。"""
    raw = BUILD / pj.name / "vga" / "screen.raw"
    r = subprocess.run([str(build(pj)), ui, str(skip), str(want), str(every), str(raw)], capture_output=True, text=True)
    if r.returncode:
        sys.exit("显示器：" + (r.stdout.strip() or f"程序异常退出（{r.returncode}）"))
    b = raw.read_bytes()
    raw.unlink()
    return [b[k:k + W * H] for k in range(0, len(b), W * H)], tuple(map(int, r.stdout.split()))


# ───────────────────────────────── 存图 ─────────────────────────────────
def chunk(t: bytes, d: bytes) -> bytes:
    return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))


def pack(rows: list[bytes]) -> bytes:
    return zlib.compress(b"".join(b"\0" + r for r in rows), 9)


def png(path: Path, frames: list[list[bytes]], ms: int = 50) -> None:
    """一幅就是普通的 PNG；几幅就是会动的 PNG（APNG），浏览器都认识。颜色 64 是留白的灰。"""
    w, h = len(frames[0][0]), len(frames[0])
    pal = b"".join(bytes((85 * (c >> 4), 85 * (c >> 2 & 3), 85 * (c & 3))) for c in range(64)) + bytes((150, 156, 166))
    o = [b"\x89PNG\r\n\x1a\n", chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 3, 0, 0, 0)), chunk(b"PLTE", pal)]
    if len(frames) > 1:
        o.append(chunk(b"acTL", struct.pack(">II", len(frames), 0)))
    n, was = 0, None
    for k, f in enumerate(frames):
        y0, y1, x0, x1 = 0, h, 0, w
        if was is not None:                                # 只存变了的那一块
            ys = [y for y in range(h) if f[y] != was[y]] or [0]
            y0, y1 = ys[0], ys[-1] + 1
            xs = [x for x in range(w) if any(f[y][x] != was[y][x] for y in range(y0, y1))] or [0]
            x0, x1 = xs[0], xs[-1] + 1
        d = pack([f[y][x0:x1] for y in range(y0, y1)])
        if len(frames) > 1:
            o.append(chunk(b"fcTL", struct.pack(">IIIIIHHBB", n, x1 - x0, y1 - y0, x0, y0, ms, 1000, 0, 0)))
            n += 1
        if k == 0:
            o.append(chunk(b"IDAT", d))
        else:
            o.append(chunk(b"fdAT", struct.pack(">I", n) + d))
            n += 1
        was = f
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"".join([*o, chunk(b"IEND", b"")]))


def half(b: bytes) -> list[bytes]:
    return [b[y * W:(y + 1) * W:2] for y in range(0, H, 2)]


def sheet(frames: list[bytes], gap: int = 12) -> list[bytes]:
    """几幅画两个一排拼在一起，长宽各减半。"""
    small = [half(b) for b in frames]
    wide, blank = W // 2, bytes([64])
    rows: list[bytes] = []
    for k in range(0, len(small), 2):
        pair = small[k:k + 2] + ([[blank * wide] * (H // 2)] if len(small) % 2 and k == len(small) - 1 else [])
        if rows:
            rows += [blank * (2 * wide + gap)] * gap
        rows += [pair[0][y] + blank * gap + pair[1][y] for y in range(H // 2)]
    return rows


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if argv else 2
    opt = {"--ui": "00", "--frame": "0", "--movie": "0", "--every": "3", "--out": ""}
    pos, i = [], 0
    while i < len(argv):
        if argv[i] in opt:
            opt[argv[i]] = argv[i + 1]
            i += 2
        else:
            pos.append(argv[i])
            i += 1
    d = Path(pos[0]) if pos else ROOT / "asic" / "tiny" / "bounce"
    pj = Project(d if (d / "info.yaml").exists() else ROOT / d)
    uis, n, every = opt["--ui"].split(","), int(opt["--movie"]), int(opt["--every"])
    out = ROOT / opt["--out"] if opt["--out"] else BUILD / pj.name / ("movie.png" if n else "screen.png")      # 相对路径从教程的根目录算起
    if n:
        frames, t = watch(pj, uis[0], int(opt["--frame"]), n, every)
        png(out, [half(b) for b in frames], round(1000 * every / 60))
        what = f"{n} 幅画的动画，每 {every} 幅取一幅"
    else:
        got = [watch(pj, u, int(opt["--frame"])) for u in uis]
        t = got[0][1]
        png(out, [sheet([g[0][0] for g in got])] if len(uis) > 1 else [[got[0][0][0][y * W:(y + 1) * W] for y in range(H)]])
        what = f"第 {opt['--frame']} 幅画" + (f"，{len(uis)} 种输入各一幅" if len(uis) > 1 else "")
    names = ("一行", "行同步", "一幅", "场同步")
    bad = [f"{a} {x} 个周期，应当是 {y}" for a, x, y in zip(names, t, SHOULD) if x != y]
    print(f"一行 {t[0]} 个周期，一幅 {t[2] / max(1, t[0]):g} 行；时钟 {HZ / 1e6:g} MHz 时每秒 {HZ / t[2]:.2f} 幅")
    print("同步信号的时序：" + ("★ 不对。" + "；".join(bad) if bad else "对，显示器认得出来"))
    print(f"{what} → {os.path.relpath(out)}，{out.stat().st_size / 1024:.0f} KB")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
