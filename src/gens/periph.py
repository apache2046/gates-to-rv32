"""“外设、DMA 与中断”那一章的生成器：从头文件抄出来的寄存器表、数据图、显示器收到的画面。数字和图片全部来自真的运行。"""
import re
import shutil
import struct
import zlib
from html import escape
from pathlib import Path

import chart
import markup
from genlib import chart_figure, code, gen, need, run, table

ROOT = Path(__file__).resolve().parents[2]
SOC = "soc"
MAX = 'PLUS="--max 90000000"'


# ───────────────────────── 寄存器表 ─────────────────────────
@gen("periph_regs")
def periph_regs(pg, pos, kw, cap):
    """pos[0]：spi、pwm、dma、video。表的内容就是 sw/lib/<名字>.h 里 #define 后面的那句注释，软件和书用的是同一份。"""
    text = (ROOT / SOC / "sw/lib" / f"{pos[0]}.h").read_text(encoding="utf-8")
    rows = []
    for m in re.finditer(r"^#define (\w+(?:\(\w\))?) +REG32\(\w+_BASE \+ (0x[0-9a-f]+)([^)]*\(\w\))?\)\s*// (\S.*?) \| (.*)$", text, re.M):
        rows.append([code(m[1]), code(m[2] + (" + 4i" if m[3] else "")), escape(m[4]), escape(m[5])])
    if len(rows) < 4:
        raise RuntimeError(f"{pos[0]}.h 里只认出 {len(rows)} 个寄存器")
    return table(["寄存器", "偏移", "读写", "内容"], rows)


# ───────────────────────── 数据图 ─────────────────────────
@gen("periph_dma")
def periph_dma(pg, pos, kw, cap):
    """DMA 比处理器自己搬快几倍：三条线，加上原始的周期数。"""
    out = run(f"make -s run-dmabench {MAX}", SOC).out
    data = [[int(x) for x in m[0].split()] for m in re.finditer(r"^ *\d+(?: +\d+){4}$", out, re.M)]
    if [d[0] for d in data] != [16, 64, 256, 1024, 4096, 16384]:
        raise RuntimeError("dmabench 的输出变了：\n" + out)
    xs = [f"{n:,} B" for n, *_ in data]
    c = chart.line_chart([("两头对齐", [cpu / dma for _, cpu, dma, _, _ in data]), ("加上照顾 cache", [cpu / sync for _, cpu, _, sync, _ in data]),
                          ("两头差一个字", [cpu / skew for _, cpu, _, _, skew in data])], xs,
                         title="DMA 比处理器自己搬快几倍（1 倍 = 一样快）", xlabel="搬多少个字节", unit=" 倍", pw=420)
    rows = [[xs[i], f"{cpu:,}", f"{dma:,}", f"{sync:,}", f"{skew:,}"] for i, (_, cpu, dma, sync, skew) in enumerate(data)]
    return chart_figure(pg, [c], cap, ["字节数", "处理器自己搬", "DMA，两头对齐", "再加上 cache_sync", "DMA，两头差一个字"], rows, ident="dmabench", src="make run-dmabench")


@gen("periph_prio")
def periph_prio(pg, pos, kw, cap):
    """急的那个中断等了多久：允许插队和不允许，各一张分布图。"""
    charts, rows = [], []
    for nest, name in ((0, "不许插队"), (1, "允许插队")):
        out = run(f'make -s run-prio DEFS=-DNEST={nest} {MAX}', SOC).out
        bins = [(int(m[1]), int(m[2])) for m in re.finditer(r"^ *(\d+) (?:- +\d+|or more): (\d+)$", out, re.M)]
        if len(bins) != 8 or sum(n for _, n in bins) != 200:
            raise RuntimeError("prio 的输出变了：\n" + out)
        charts.append(chart.col_chart([n for _, n in bins], [str(a) for a, _ in bins], title=name, vmax=200, pw=290, series=nest + 1,
                                      xlabel="等了多少个周期（每格 200 个）", note="200 次里有几次"))
        average, worst = need(out, r"waited (\d+) cycles", int), need(out, r"average, (\d+) at worst", int)
        rows.append([name, f"{average:,}", f"{worst:,}"] + [str(n) for _, n in bins])
    return chart_figure(pg, charts, cap, ["", "平均", "最长"] + [f"{200 * k} 起" for k in range(8)], rows, ident="prio", src="make run-prio")


# ───────────────────────── 画面 ─────────────────────────
def pixels(png: Path) -> list[bytes]:
    """读一张 8 位的 PNG，返回每一行还原以后的字节。只为检查画面用。"""
    raw = png.read_bytes()
    at, data = 8, b""
    while at < len(raw):
        n, kind = struct.unpack(">I4s", raw[at:at + 8])
        body = raw[at + 8:at + 8 + n]
        if kind == b"IHDR":
            w, h, depth, color = struct.unpack(">IIBB", body[:10])
        elif kind == b"IDAT":
            data += body
        at += 12 + n
    bpp = {0: 1, 2: 3, 3: 1}[color]
    if depth != 8:
        raise RuntimeError(f"{png}：每个样点 {depth} 位，这里只认 8 位")
    flat, line, out, last = zlib.decompress(data), w * bpp, [], bytes(w * bpp)
    for y in range(h):
        kind, cur = flat[y * (line + 1)], bytearray(flat[y * (line + 1) + 1:(y + 1) * (line + 1)])
        for i in range(line):
            a, b, c = cur[i - bpp] if i >= bpp else 0, last[i], last[i - bpp] if i >= bpp else 0
            p = a + b - c
            paeth = a if abs(p - a) <= abs(p - b) and abs(p - a) <= abs(p - c) else b if abs(p - b) <= abs(p - c) else c
            cur[i] = (cur[i] + (0, a, b, (a + b) // 2, paeth)[kind]) & 255
        last = bytes(cur)
        out.append(last)
    return out


def keep(pg, path: Path, name: str) -> str:
    """把图片放进 book/img，返回网页里用的地址。"""
    out = ROOT / "book/img"
    out.mkdir(parents=True, exist_ok=True)
    name = f"{pg.ch['id']}-{name}.png"
    if not (out / name).exists() or (out / name).read_bytes() != path.read_bytes():
        shutil.copyfile(path, out / name)
    pg.stats["img"] += 1
    return f"img/{name}"


@gen("periph_shot")
def periph_shot(pg, pos, kw, cap):
    """pos：程序名 [第几帧]。运行它，把显示器收到的那一帧放到页面上。"""
    app, frame = pos[0], int(pos[1]) if len(pos) > 1 else 1
    file = f"build/{app}-{frame:04d}.png"
    res = run(f"make -s run-{app} {MAX}", SOC, save=[file])
    src = keep(pg, res.files[file], f"{app}-{frame}")
    art = f'<img src="{src}" alt="{escape(markup.plain(cap))}" loading="lazy" style="width:640px">'
    return markup.figure(pg, art, cap, cls="pic", ident=app, src=f"显示器收到的第 {frame} 帧，make run-{app}")


@gen("periph_tear")
def periph_tear(pg, pos, kw, cap):
    """连着的几帧，上面一排直接画在正在显示的画面上，下面一排两块缓冲轮流用；并且数出全部的帧里有几帧是撕开的。"""
    show, html = range(3, 7), []
    for buffers, name in ((1, "只有一块画面"), (2, "两块轮流用")):
        files = [f"build/tear{buffers}-{f:04d}.png" for f in range(2, 11)]
        res = run(f'make -s run-tear DEFS=-DBUFFERS={buffers} BUFFERS={buffers} {MAX}', SOC, save=files)
        torn = sum(len(set(pixels(res.files[f]))) > 1 for f in files)
        if (torn > 0) != (buffers == 1):
            raise RuntimeError(f"BUFFERS={buffers}：{torn} 帧撕开了，和正文说的不一样")
        cells = "".join(f'<span style="display:block"><img src="{keep(pg, res.files[f"build/tear{buffers}-{n:04d}.png"], f"tear{buffers}-{n}")}" '
                        f'alt="{name}，第 {n} 帧" loading="lazy" style="width:186px;display:block"><small>第 {n} 帧</small></span>' for n in show)
        html.append(f'<div style="margin:6px 0"><b>{name}</b>：{len(files)} 帧里有 {torn} 帧是撕开的</div>'
                    f'<div style="display:flex;gap:10px;flex-wrap:wrap;justify-content:center;text-align:center">{cells}</div>')
    return markup.figure(pg, "".join(html), cap, cls="pic", ident="tear", src="显示器收到的画面，make run-tear", zoom=False)
