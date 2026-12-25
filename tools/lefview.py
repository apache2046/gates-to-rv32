"""看一个标准单元的版图抽象（LEF）和晶体管网表（SPICE）。

    python3 tools/lefview.py lef   NAME [--json] [--svg FILE]   单元尺寸、每个引脚的层和矩形、障碍物（OBS）
    python3 tools/lefview.py spice NAME [--json]                子电路里的晶体管：类型、四个端点、W / L
    python3 tools/lefview.py tech --pdk ics55 [--json]          工艺 LEF 里各层金属的走线间距、线宽，单元格（SITE）大小

NAME 可以写短名（nand2_1、NAND2X1）、全名（sky130_fd_sc_hd__nand2_1、NAND2X1_9TSVT），也可以直接给文件路径。
--pdk 选工艺库（见 tools/pdks.py）：sky130（默认，每个单元一个 .lef / .spice 文件，只下载了十几个常用的）、
ics55 和 ihp（全部单元在一个 .lef 和一个网表文件里）。
--svg 按比例画出单元的抽象：外框、电源轨、各层引脚形状（标上引脚名）、OBS，方便核对几何是否读对。
只用标准库。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

import pdks

ROOT = Path(__file__).resolve().parents[1]
P = pdks.get("sky130")          # 当前选的工艺库；main() 按 --pdk 改


def cell_file(name: str, kind: str) -> tuple[Path, str]:
    """(文件, 单元全名)。kind 是 lef 或 spice。"""
    p = Path(name)
    if p.suffix in (".lef", ".spice", ".cdl") and p.exists():
        return p.resolve(), ""
    short = pdks.short_of(P, name)
    p = pdks.view_file(P, kind, short)
    if not p.exists():
        sys.exit(f"找不到 {shown(p)}\n先运行 {P['setup']} 下载 {P['label']} 的文件。")
    return p, pdks.full_of(P, short)


def pick(items: list[dict], full: str, path: Path) -> dict:
    """文件里可能有很多单元（ICsprout55 的 LEF / CDL），按名字挑；每单元一个文件时就是第一个。"""
    if not items:
        sys.exit(f"{shown(path)} 里没有单元")
    if not full or len(items) == 1:
        return items[0]
    for it in items:
        if it["name"].upper() == full.upper():
            return it
    near = [it["name"] for it in items if pdks.short_of(P, full).split("X")[0] in it["name"]][:12]
    sys.exit(f"{shown(path)} 里没有 {full}" + (f"；相近的有：{' '.join(near)}" if near else ""))


def shown(p: Path) -> str:
    try:
        return str(p.relative_to(ROOT))
    except ValueError:
        return str(p)


def dwidth(s: str) -> int:
    return sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in s)


def table(headers: list[str], rows: list[list], right: set[int] = frozenset(), indent: str = "  ") -> str:
    """对齐的纯文本表格（中文字符按两格宽算）。"""
    cells = [[str(v) for v in r] for r in rows]
    widths = [max([dwidth(h)] + [dwidth(r[i]) for r in cells]) for i, h in enumerate(headers)]
    padc = lambda s, i: (" " * (widths[i] - dwidth(s)) + s) if i in right else (s + " " * (widths[i] - dwidth(s)))
    out = [indent + "  ".join(padc(h, i) for i, h in enumerate(headers)).rstrip(),
           indent + "  ".join("-" * w for w in widths)]
    out += [indent + "  ".join(padc(v, i) for i, v in enumerate(r)).rstrip() for r in cells]
    return "\n".join(out)


# ───────────────────────────── LEF ─────────────────────────────

def lef_tokens(text: str) -> list[str]:
    toks: list[str] = []
    for line in text.splitlines():
        line = re.sub(r'#.*', "", line) if '"' not in line else line   # 注释：# 到行尾
        for t in line.split():
            if t.endswith(";") and t != ";":
                toks += [t[:-1], ";"]
            else:
                toks.append(t)
    return toks


class LefReader:
    def __init__(self, toks: list[str]):
        self.t, self.i = toks, 0

    def more(self) -> bool:
        return self.i < len(self.t)

    def next(self) -> str:
        tok = self.t[self.i]
        self.i += 1
        return tok

    def statement(self, first: str) -> list[str]:
        """读到 ; 为止（不含 ;），返回 [first, …]。"""
        out = [first]
        while self.more():
            tok = self.next()
            if tok == ";":
                break
            out.append(tok)
        return out


def _nums(xs: list[str]) -> list[float]:
    return [float(x) for x in xs]


def read_geometry(rd: LefReader) -> dict[str, dict]:
    """PORT … END 或 OBS … END 里的几何：按层收集 RECT / POLYGON。"""
    layers: dict[str, dict] = {}
    cur = None
    while rd.more():
        tok = rd.next()
        if tok == "END":
            break
        st = rd.statement(tok)
        kw = st[0].upper()
        args = st[1:]
        if args and args[0].upper() == "MASK":        # RECT MASK n x1 y1 x2 y2
            args = args[2:]
        if kw == "LAYER":
            cur = layers.setdefault(st[1], {"rects": [], "polygons": []})
        elif kw == "RECT" and cur is not None:
            x1, y1, x2, y2 = _nums(args[:4])
            cur["rects"].append([min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2)])
        elif kw == "POLYGON" and cur is not None:
            v = _nums(args)
            cur["polygons"].append([[v[k], v[k + 1]] for k in range(0, len(v) - 1, 2)])
        # WIDTH、PATH、VIA、CLASS 等与本工具无关，跳过
    return layers


def parse_lef(text: str) -> dict:
    rd = LefReader(lef_tokens(text))
    macros = []
    head = {}
    while rd.more():
        tok = rd.next()
        up = tok.upper()
        if up == "MACRO":
            macros.append(read_macro(rd, rd.next()))
        elif up == "END":
            if rd.more():
                rd.next()                                   # END LIBRARY
        else:
            st = rd.statement(tok)
            head[st[0]] = " ".join(st[1:])
    return {"header": head, "macros": macros}


def read_macro(rd: LefReader, name: str) -> dict:
    m = {"name": name, "class": None, "origin": [0.0, 0.0], "size": None, "symmetry": None, "site": None,
         "pins": [], "obs": {}}
    while rd.more():
        tok = rd.next()
        up = tok.upper()
        if up == "END":
            rd.next()                                       # END <macro 名>
            break
        if up == "PIN":
            m["pins"].append(read_pin(rd, rd.next()))
        elif up == "OBS":
            for lay, g in read_geometry(rd).items():
                o = m["obs"].setdefault(lay, {"rects": [], "polygons": []})
                o["rects"] += g["rects"]
                o["polygons"] += g["polygons"]
        else:
            st = rd.statement(tok)
            k = st[0].upper()
            if k == "SIZE":
                m["size"] = [float(st[1]), float(st[3])]
            elif k == "ORIGIN":
                m["origin"] = _nums(st[1:3])
            elif k == "CLASS":
                m["class"] = " ".join(st[1:])
            elif k == "SYMMETRY":
                m["symmetry"] = " ".join(st[1:])
            elif k == "SITE":
                m["site"] = " ".join(st[1:])
    return m


def read_pin(rd: LefReader, name: str) -> dict:
    p = {"name": name, "direction": None, "use": None, "shape": None, "antenna": {}, "layers": {}}
    while rd.more():
        tok = rd.next()
        up = tok.upper()
        if up == "END":
            rd.next()                                       # END <引脚名>
            break
        if up == "PORT":
            for lay, g in read_geometry(rd).items():
                o = p["layers"].setdefault(lay, {"rects": [], "polygons": []})
                o["rects"] += g["rects"]
                o["polygons"] += g["polygons"]
            continue
        st = rd.statement(tok)
        k = st[0].upper()
        if k == "DIRECTION":
            p["direction"] = st[1].lower()
        elif k == "USE":
            p["use"] = st[1].lower()
        elif k == "SHAPE":
            p["shape"] = st[1].lower()
        elif k.startswith("ANTENNA"):
            p["antenna"][st[0]] = float(st[1]) if re.fullmatch(r"[-+.\deE]+", st[1]) else " ".join(st[1:])
    return p


def area_of(g: dict) -> float:
    a = sum((r[2] - r[0]) * (r[3] - r[1]) for r in g["rects"])
    for poly in g["polygons"]:
        a += abs(sum(poly[k][0] * poly[k - 1][1] - poly[k - 1][0] * poly[k][1] for k in range(len(poly)))) / 2
    return a


def print_lef(path: Path, m: dict) -> None:
    w, h = m["size"]
    print(f"单元   {m['name']}（{shown(path)}）")
    print(f"尺寸   {w:g} × {h:g} µm，面积 {w * h:.4f} µm²；SITE {m['site']}")
    print("\n引脚")
    rows = []
    for p in m["pins"]:
        lay = "，".join(f"{k} {len(g['rects']) + len(g['polygons'])} 块" for k, g in p["layers"].items())
        rows.append([p["name"], p["direction"] or "", p["use"] or "", p["shape"] or "", lay])
    print(table(["引脚", "方向", "用途", "形状", "在哪一层，有几块图形"], rows))
    if m["obs"]:
        print("\nOBS（障碍物：单元内部的连线，布线器不能从这里走）")
        for k, g in m["obs"].items():
            print(f"  {k:6s} {len(g['rects']) + len(g['polygons'])} 块，{area_of(g):.4f} µm²")
    else:
        print("\nOBS    空")


# ─── SVG ───

LAYER_STYLE = {      # 填充色、透明度、描边；不同层不同颜色，OBS 另用灰色斜线
    "nwell": ("#e8e3c8", 0.5), "li1": ("#9b7fd1", 0.55), "mcon": ("#333333", 0.8),
    "met1": ("#4f8fd6", 0.45), "via": ("#222222", 0.8), "met2": ("#d68a4f", 0.45),
}


def svg_cell(m: dict) -> str:
    w, h = m["size"]
    s = 160.0                                     # 每 µm 的像素数
    pad = 0.6                                     # µm，留边（电源轨会伸出单元外框）
    geo = [g for p in m["pins"] for g in p["layers"].values()] + list(m["obs"].values())
    ys = [0.0, h] + [y for g in geo for r in g["rects"] for y in (r[1], r[3])] + \
        [pt[1] for g in geo for pts in g["polygons"] for pt in pts]
    y0, y1 = min(ys) - pad, max(ys) + pad
    x0, x1 = -pad, w + pad + 1.6                  # 右边留出图例
    W, H = (x1 - x0) * s, (y1 - y0) * s
    X = lambda x: (x - x0) * s
    Y = lambda y: (y1 - y) * s                    # LEF 的 y 向上，SVG 的 y 向下
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W:.0f}" height="{H:.0f}" '
           f'viewBox="0 0 {W:.0f} {H:.0f}" font-family="Helvetica, Arial, sans-serif">',
           '<defs><pattern id="obs" width="6" height="6" patternUnits="userSpaceOnUse" '
           'patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="6" stroke="#888" stroke-width="1.2"/>'
           '</pattern></defs>',
           f'<rect x="0" y="0" width="{W:.0f}" height="{H:.0f}" fill="#ffffff"/>',
           f'<title>{m["name"]}</title>']

    def rect(r, fill, op, stroke="none", extra=""):
        return (f'<rect x="{X(r[0]):.1f}" y="{Y(r[3]):.1f}" width="{(r[2] - r[0]) * s:.1f}" '
                f'height="{(r[3] - r[1]) * s:.1f}" fill="{fill}" fill-opacity="{op}" stroke="{stroke}"{extra}/>')

    def poly(pts, fill, op):
        return (f'<polygon points="{" ".join(f"{X(x):.1f},{Y(y):.1f}" for x, y in pts)}" '
                f'fill="{fill}" fill-opacity="{op}"/>')

    # 单元外框
    out.append(rect([0, 0, w, h], "#f6f6f6", 1))
    used = []
    order = ["li1", "mcon", "met1", "via", "met2"]
    # OBS：该层颜色淡一些，再叠一层灰色斜线
    for lay in sorted(m["obs"], key=lambda k: order.index(k) if k in order else 99):
        g = m["obs"][lay]
        fill, op = LAYER_STYLE.get(lay, ("#5aa36b", 0.45))
        for r in g["rects"]:
            out.append(rect(r, fill, op * 0.45, "none"))
            out.append(rect(r, "url(#obs)", 1, fill, ' stroke-width="0.6"'))
        for pts in g["polygons"]:
            out.append(poly(pts, fill, op * 0.45))
            out.append(poly(pts, "url(#obs)", 1))
        used.append((f"OBS {lay}", fill, op * 0.45))
    layers = sorted({k for p in m["pins"] for k in p["layers"]}, key=lambda k: order.index(k) if k in order else 99)
    for lay in layers:
        fill, op = LAYER_STYLE.get(lay, ("#5aa36b", 0.45))
        used.append((f"引脚 {lay}", fill, op))
        for p in m["pins"]:
            g = p["layers"].get(lay)
            if not g:
                continue
            for r in g["rects"]:
                out.append(rect(r, fill, op, fill, ' stroke-width="0.8"'))
            for pts in g["polygons"]:
                out.append(poly(pts, fill, op))
    # 引脚名：写在该引脚最大的那块矩形中间（优先最低的金属层）
    for p in m["pins"]:
        best = None
        for lay in layers:
            g = p["layers"].get(lay)
            if g and g["rects"]:
                cand = [r for r in g["rects"] if not (p["use"] in ("power", "ground") and r[2] - r[0] >= w)] \
                    or g["rects"]
                best = max(cand, key=lambda r: (r[2] - r[0]) * (r[3] - r[1]))
                break
        if best is None:
            continue
        if p["use"] in ("power", "ground"):          # 电源轨：名字写在单元左侧外面
            rail = max((r for g in p["layers"].values() for r in g["rects"]), key=lambda r: r[2] - r[0])
            cx, cy, anchor = -0.08, (rail[1] + rail[3]) / 2, "end"
        else:
            cx, cy, anchor = (best[0] + best[2]) / 2, (best[1] + best[3]) / 2, "middle"
        out.append(f'<text x="{X(cx):.1f}" y="{Y(cy) + 5:.1f}" font-size="15" font-weight="bold" '
                   f'text-anchor="{anchor}" fill="#111111">{p["name"]}</text>')
    # 单元外框的虚线画在最上面，免得被电源轨盖住
    out.append(rect([0, 0, w, h], "none", 1, "#000000", ' stroke-width="1.5" stroke-dasharray="6 4"'))
    # 尺寸与图例
    out.append(f'<text x="{X(w / 2):.1f}" y="{H - 8:.1f}" font-size="13" text-anchor="middle" fill="#333333">'
               f'{m["name"]}  {w:g} × {h:g} µm</text>')
    lx, ly = X(w + 0.35), 24
    for k, (lab, fill, op) in enumerate(used + [("单元外框", "#f6f6f6", 1)]):
        y = ly + k * 24
        out.append(f'<rect x="{lx:.1f}" y="{y:.1f}" width="18" height="14" fill="{fill}" fill-opacity="{op}" '
                   f'stroke="#555555" stroke-width="0.6"/>')
        if lab.startswith("OBS"):
            out.append(f'<rect x="{lx:.1f}" y="{y:.1f}" width="18" height="14" fill="url(#obs)"/>')
        out.append(f'<text x="{lx + 24:.1f}" y="{y + 12:.1f}" font-size="12" fill="#222222">{lab}</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


# ───────────────────────────── SPICE ─────────────────────────────

SUFFIX = {"t": 1e12, "g": 1e9, "meg": 1e6, "k": 1e3, "mil": 25.4e-6, "m": 1e-3, "u": 1e-6, "n": 1e-9,
          "p": 1e-12, "f": 1e-15, "a": 1e-18}


def spice_number(s: str) -> float:
    m = re.fullmatch(r"([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)(meg|mil|[tgkmunpfa])?[a-z]*", s.strip().lower())
    if not m:
        raise ValueError(f"不是 SPICE 数值：{s}")
    return float(m.group(1)) * SUFFIX.get(m.group(2) or "", 1.0)


def parse_spice(text: str) -> list[dict]:
    lines: list[str] = []
    for raw in text.splitlines():
        line = raw.split("$", 1)[0].rstrip()             # $ 之后是行内注释（ngspice）
        if not line.strip() or line.lstrip().startswith("*"):
            continue
        if line.lstrip().startswith("+") and lines:
            lines[-1] += " " + line.lstrip()[1:]
        else:
            lines.append(line.strip())
    subckts, cur = [], None
    for line in lines:
        tok = line.split()
        head = tok[0].lower()
        if head == ".subckt":
            pins = [t for t in tok[2:] if "=" not in t]
            cur = {"name": tok[1], "pins": pins, "devices": [], "others": []}
            subckts.append(cur)
        elif head == ".ends":
            cur = None
        elif cur is not None and head[0] in "xm":
            pos = [t for t in tok[1:] if "=" not in t]
            params = dict(t.split("=", 1) for t in tok[1:] if "=" in t)
            model = pos[-1]
            nodes = pos[:-1]
            low = model.lower()
            # sky130：sky130_fd_pr__nfet_01v8；ICsprout55 的 CDL：nm1p2_svt_lp / pm1p2_svt_lp
            kind = "nfet" if "nfet" in low or "nmos" in low or re.match(r"n(m|ch)", low) else \
                "pfet" if "pfet" in low or "pmos" in low or re.match(r"p(m|ch)", low) else None
            if kind is None or len(nodes) != 4:
                cur["others"].append(line)
                continue
            p = {k.lower(): v for k, v in params.items()}
            scale = P["spice_len"]
            dev = {"name": tok[0], "type": kind, "model": model,
                   "drain": nodes[0], "gate": nodes[1], "source": nodes[2], "bulk": nodes[3],
                   "w_raw": p.get("w"), "l_raw": p.get("l"),
                   "w_um": round(spice_number(p["w"]) * scale, 9) if "w" in p else None,
                   "l_um": round(spice_number(p["l"]) * scale, 9) if "l" in p else None,
                   "mult": float(spice_number(p.get("m", p.get("mult", "1"))))}
            cur["devices"].append(dev)
        elif cur is not None:
            cur["others"].append(line)
    return subckts


def print_spice(path: Path, sc: dict) -> None:
    devs = sc["devices"]
    n = sum(1 for d in devs if d["type"] == "nfet")
    p = sum(1 for d in devs if d["type"] == "pfet")
    print(f"子电路 {sc['name']}（{shown(path)}）")
    print(f"端口   {' '.join(sc['pins'])}")
    print(f"晶体管 {len(devs)} 个：nfet {n}，pfet {p}"
          + (f"；另有 {len(sc['others'])} 行不是晶体管" if sc["others"] else ""))
    if not devs:
        return
    models = sorted({d["model"] for d in devs})
    print(f"模型   {'，'.join(models)}")
    rows = [[d["name"], d["type"], d["drain"], d["gate"], d["source"], d["bulk"], f"{d['w_um']:.3f}",
             f"{d['l_um']:.3f}"] for d in devs]
    print(table(["实例", "类型", "漏 drain", "栅 gate", "源 source", "体 bulk", "W（µm）", "L（µm）"],
                rows, right={6, 7}))
    print("  " + P["spice_note"])
    print("  端点的次序照网表：漏、栅、源、体。MOS 管的漏和源是对称的，网表里谁写在前面没有含义。")


# ───────────────────────────── 工艺 LEF：金属层与单元格 ─────────────────────────────

def tech_info() -> dict:
    if not P.get("techlef"):
        sys.exit(f"{P['label']} 的工艺 LEF 没有随课程下载。")
    tpath = P["dir"] / P["techlef"]
    cpath = P["dir"] / P["lef"]
    for p in (tpath, cpath):
        if not p.exists():
            sys.exit(f"找不到 {shown(p)}\n先运行 {P['setup']}。")
    text = tpath.read_text(encoding="utf-8", errors="replace")
    layers = []
    for m in re.finditer(r"^LAYER\s+(\S+)\s*\n(.*?)^END\s+\1\b", text, re.M | re.S):
        body = m.group(2)
        if not re.search(r"^\s*TYPE\s+ROUTING", body, re.M):
            continue

        def num(key: str, nth: int = 1):
            k = re.search(rf"^\s*{key}\s+([\d.]+)(?:\s+([\d.]+))?", body, re.M)
            return float(k.group(nth) or k.group(1)) if k else None
        d = re.search(r"^\s*DIRECTION\s+(\w+)", body, re.M)
        way = d.group(1).lower() if d else None
        spacing = num("SPACING")
        if spacing is None:                                 # 间距写成表格时，取最窄的线对应的那一行
            k = re.search(r"SPACINGTABLE.*?WIDTH\s+[\d.]+\s+([\d.]+)", body, re.S)
            spacing = float(k.group(1)) if k else None
        # PITCH 后面有两个数时，依次是左右方向和上下方向的间距；水平走线用后一个
        layers.append({"layer": m.group(1), "direction": way, "pitch": num("PITCH", 2 if way == "horizontal" else 1), "width": num("WIDTH"),
                       "spacing": spacing, "height": num("HEIGHT"), "thickness": num("THICKNESS")})
    sites = []
    for m in re.finditer(r"^SITE\s+(\S+)\s*\n(.*?)^END\s+\1\b", cpath.read_text(encoding="utf-8", errors="replace"), re.M | re.S):
        s = re.search(r"SIZE\s+([\d.]+)\s+BY\s+([\d.]+)", m.group(2))
        if s:
            sites.append({"site": m.group(1), "width": float(s.group(1)), "height": float(s.group(2))})
    return {"techlef": str(tpath), "cell_lef": str(cpath), "routing_layers": layers, "sites": sites}


def print_tech(d: dict) -> None:
    print(f"工艺 LEF  {shown(Path(d['techlef']))}")
    g = lambda v: "-" if v is None else f"{v:g}"
    thick = any(x["thickness"] for x in d["routing_layers"])
    rows = [[x["layer"], {"horizontal": "水平", "vertical": "垂直"}.get(x["direction"], x["direction"] or ""), g(x["pitch"]), g(x["width"]), g(x["spacing"])]
            + ([g(x["thickness"])] if thick else []) for x in d["routing_layers"]]
    print(table(["金属层", "走线方向", "走线间距 pitch", "最小线宽", "最小线间距"] + (["厚度"] if thick else []), rows, right={2, 3, 4, 5}))
    print("  单位 µm。pitch 是相邻两条走线中心之间的距离。")
    first = d["routing_layers"][0] if d["routing_layers"] else None
    for s in d["sites"]:
        print(f"单元格（site）{s['width']:g} × {s['height']:g} µm：单元的宽度是 {s['width']:g} µm 的整数倍，高度就是 {s['height']:g} µm"
              + (f"，合 {s['height'] / first['pitch']:g} 条 {first['layer']} 走线" if first and first["pitch"] else ""))


# ───────────────────────────── main ─────────────────────────────

def main() -> None:
    global P
    ap = argparse.ArgumentParser(description="看标准单元的 LEF 和 SPICE（sky130、ICsprout55 或 IHP SG13G2）。",
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--json", action="store_true")
    common.add_argument("--pdk", default="sky130", choices=sorted(pdks.PDKS), help="工艺库（默认 sky130）")
    p = sub.add_parser("lef", help="单元的版图抽象", parents=[common])
    p.add_argument("name")
    p.add_argument("--svg", metavar="FILE", help="把单元抽象画成 SVG")
    p = sub.add_parser("spice", help="单元的晶体管网表", parents=[common])
    p.add_argument("name")
    sub.add_parser("tech", help="工艺 LEF：金属层的走线间距、线宽，单元格的大小", parents=[common])
    a = ap.parse_args()
    P = pdks.get(a.pdk)

    if a.cmd == "tech":
        d = tech_info()
        if a.json:
            json.dump(d, sys.stdout, ensure_ascii=False, indent=1)
            print()
        else:
            print_tech(d)
        return

    if a.cmd == "lef":
        path, full = cell_file(a.name, "lef")
        lef = parse_lef(path.read_text(encoding="utf-8", errors="replace"))
        m = pick(lef["macros"], full, path)
        if a.svg:
            out = Path(a.svg)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(svg_cell(m), encoding="utf-8")
        if a.json:
            json.dump({"file": str(path), "units": "µm", **m}, sys.stdout, ensure_ascii=False, indent=1)
            print()
        else:
            print_lef(path, m)
            if a.svg:
                print(f"\nSVG 写到 {a.svg}")
    else:
        path, full = cell_file(a.name, "spice")
        sc = pick(parse_spice(path.read_text(encoding="utf-8", errors="replace")), full, path)
        if a.json:
            devs = sc["devices"]
            json.dump({"file": str(path), "subckt": sc["name"], "pins": sc["pins"], "units": "µm",
                       "totals": {"devices": len(devs), "nfet": sum(d["type"] == "nfet" for d in devs),
                                  "pfet": sum(d["type"] == "pfet" for d in devs)},
                       "devices": devs, "other_lines": sc["others"]}, sys.stdout, ensure_ascii=False, indent=1)
            print()
        else:
            print_spice(path, sc)


if __name__ == "__main__":
    main()
