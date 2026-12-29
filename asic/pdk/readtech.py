"""读工艺文件：技术 LEF、Magic 的提取规则、OpenRCX 的查找表、晶体管模型库里的参数。每种格式一个小函数，只用标准库。

    python3 readtech.py lef             技术 LEF 里每一层金属和过孔：线宽、间距、轨道、电阻
    python3 readtech.py cell inv_1      单元 LEF：多大，引脚在哪里
    python3 readtech.py rcx met2        OpenRCX 的一张表：这一层的线，旁边的线隔多远，每微米多大电容
    python3 readtech.py stack           从 Magic 的提取规则里抄出来：每一层多高、多厚，用什么材料也看不出来
"""
from __future__ import annotations

import re
import sys

from kit import CELL_LEF, DATA, EXTRACT, RCX, TLEF, TRACKS, read, table

METALS = ["met1", "met2", "met3", "met4", "met5"]
ROUTING = ["li1", *METALS]
VIAS = ["mcon", "via", "via2", "via3", "via4"]                           # 从 li1 往上，一层一层连上去


# ───────────────────────── LEF ─────────────────────────
def lef_layers(text: str = "") -> dict[str, dict]:
    """技术 LEF：{层: {"TYPE": "ROUTING", "WIDTH": [0.14], "RESISTANCE": [0.125], …}}。只收“一个词加几个数”的语句。"""
    out, cur = {}, None
    for line in (text or read(TLEF)).splitlines():
        w = line.split("#")[0].replace(";", " ").split()
        if not w:
            continue
        if w[0] == "LAYER" and len(w) == 2 and cur is None:
            cur = out.setdefault(w[1], {})
        elif w[0] == "END" and len(w) == 2 and w[1] in out:
            cur = None
        elif w[0] in ("VIA", "VIARULE", "SITE"):                         # 后面是过孔的图形，这里不要
            cur = {}
        elif w[0] == "END":
            cur = None
        elif cur is not None:
            nums = [float(x) for x in w[1:] if re.fullmatch(r"-?[\d.]+(E-?\d+)?", x)]
            if w[0] == "WIDTH" and len(nums) == 2:                       # 间距表里的一行：线宽到了 nums[0]，就要隔 nums[1]
                cur.setdefault("SPACING", [nums[1]])
                cur["WIDE"] = nums
                continue
            cur.setdefault(w[0] + (" " + w[1] if w[0] in ("ENCLOSURE",) else ""), nums or (w[1] if len(w) > 1 else ""))
    return out


def lef_cell(name: str) -> dict:
    """单元 LEF 里的一个：{"size": (宽, 高), "pins": {引脚: (方向, [(层, x0, y0, x1, y1)])}, "obs": […]}，单位微米。"""
    text = read(CELL_LEF)
    full = "sky130_fd_sc_hd__" + name
    a = text.find(f"MACRO {full}\n")
    if a < 0:
        sys.exit(f"没有这个单元：{name}")
    pins, obs, pin, layer, size = {}, [], None, "", (0.0, 0.0)
    for line in text[a:text.index(f"END {full}\n", a)].splitlines():
        w = line.replace(";", " ").split()
        if w[:1] == ["SIZE"]:
            size = (float(w[1]), float(w[3]))
        elif w[:1] == ["PIN"]:
            pin = w[1]
            pins[pin] = ["", []]
        elif w[:1] == ["DIRECTION"]:
            pins[pin][0] = w[1]
        elif w[:1] == ["OBS"]:
            pin = None
        elif w[:1] == ["LAYER"]:
            layer = w[1]
        elif w[:1] == ["RECT"]:
            (pins[pin][1] if pin else obs).append((layer, *map(float, w[1:5])))
    return {"size": size, "pins": pins, "obs": obs}


# ───────────────────────── Magic 的提取规则 ─────────────────────────
def magic() -> dict[str, dict]:
    """{"height": {层: (底面高度, 厚)}, "ohm": {层或过孔: 欧姆}, "cap": {层: (对衬底每 µm²，每 µm 边长)}, "side": {层: (k, a)}}。电容的单位是 aF。"""
    text = read(EXTRACT)
    typical = text[text.index("variants (),(orig),(si)\n\n resist"):text.index("variants (hrhc),(hrlc)")]
    caps = text[text.index("# Nominal capacitances"):]
    name = {"allli": "li1", "poly": "poly", **{f"allm{k}": f"met{k}" for k in range(1, 6)}}
    via = {"mcon": "mcon", "m2c": "via", "m3c": "via2", "via3": "via3", "via4": "via4", "pc,xpc": "多晶硅上的 licon", "ndc,nsc": "N 扩散区上的 licon", "pdc,psc": "P 扩散区上的 licon"}
    out: dict = {"height": {}, "ohm": {}, "cap": {}, "side": {}}
    for m in re.finditer(r"^ height\s+(\w+)\s+(-?[\d.]+)\s+([\d.]+)", text, re.M):
        key = {"allpoly": "poly", "allli": "li1", "mcon": "mcon", "alldiff": "diff", "v1": "via", "v2": "via2", "v3": "via3", "v4": "via4", "mimcap": "capm", "mimcap2": "cap2m",
               "alldiffcont": "licon"}.get(m[1]) or name.get(m[1])
        if key:
            out["height"][key] = (float(m[2]), float(m[3]))
    for m in re.finditer(r"^ resist \((\w+)\)/\w+\s+(\d+)\s*$", typical, re.M):
        if m[1] in name:
            out["ohm"][name[m[1]]] = float(m[2]) / 1000                 # 文件里是毫欧
        elif m[1] in ("nwell", "allpolynonres"):
            out["ohm"][{"nwell": "nwell", "allpolynonres": "poly"}[m[1]]] = float(m[2]) / 1000
    for m in re.finditer(r"^ contact ([\w,]+)\s+(\d+)\s*$", typical, re.M):
        if m[1] in via:
            out["ohm"][via[m[1]]] = float(m[2]) / 1000
    for k, layer in name.items():
        area = re.search(rf"^ defaultareacap\s+\*?{k} \w+ ([\d.]+)", caps, re.M)
        edge = re.search(rf"^ defaultperimeter\s+\*?{k} \w+ ([\d.]+)", caps, re.M)
        side = re.search(rf"^ defaultsidewall\s+\*?{k} \w+\s+([\d.]+) (-?[\d.]+)", caps, re.M)
        out["cap"][layer] = (float(area[1]), float(edge[1]))
        out["side"][layer] = (float(side[1]), float(side[2]))
    return out


# ───────────────────────── OpenRCX 的表 ─────────────────────────
def rcx(layer: str, over: str = "", under: str = "") -> tuple[float, list[tuple[float, float, float, float]]]:
    """（线宽 µm，[(线距 µm, 对一边邻居的电容, 其余的电容（一半）, 电阻（一半）)]），电容 fF/µm，电阻 Ω/µm。
    over：下面整片铺着哪一层（不写就是衬底）；under：上面整片铺着哪一层。最后一行是旁边没有别的线。"""
    num = {n: k for k, n in enumerate(ROUTING, 1)}
    head = f"Metal {num[layer]} OVER {num[over] if over else 0}" + (f" UNDER {num[under]}" if under else "")
    if under and not over:
        head = f"Metal {num[layer]} UNDER {num[under]}"
    text = read(RCX)
    block = text[text.index(head + "\n"):]
    m = re.search(r"DIST count \d+ width ([\d.]+)\n(.*?)END DIST", block, re.S)
    return float(m[1]), [(s, cc * 1000, cf * 1000, r * 1000) for s, cc, cf, r in ([float(x) for x in t.split()] for t in m[2].strip().splitlines())]


# ───────────────────────── 命令 ─────────────────────────
def cmd_lef() -> None:
    d = lef_layers()
    tracks = {(w[0], w[1]): float(w[3]) for w in map(str.split, read(TRACKS).splitlines()) if w}
    rows = []
    for n in ROUTING:
        q = d[n]
        rows.append([n, {"HORIZONTAL": "横", "VERTICAL": "竖"}[q["DIRECTION"]], f"{q['WIDTH'][0]:g}", f"{tracks[n, 'X' if q['DIRECTION'] == 'VERTICAL' else 'Y']:g}", f"{q['AREA'][0]:g}", f"{q['THICKNESS'][0]:g}",
                     f"{q['RESISTANCE'][0]:g}", f"{q.get('DCCURRENTDENSITY', [0])[0]:g}" if "DCCURRENTDENSITY" in q else "没有写"])
    print("技术 LEF，走线的层（长度 µm，面积 µm²）：")
    print(table(["层", "走向", "最细", "轨道间距", "最小面积", "厚", "每方块 Ω", "每 µm 宽最多 mA"], rows))
    print("过孔：")
    print(table(["孔", "边长", "孔间距", "一个多少 Ω", "一个最多 mA"], [[n, f"{d[n]['WIDTH'][0]:g}", f"{d[n]['SPACING'][0]:g}", f"{d[n]['RESISTANCE'][0]:g}", f"{d[n]['DCCURRENTDENSITY'][0]:g}"] for n in VIAS]))


def cmd_cell(name: str) -> None:
    c = lef_cell(name)
    print(f"{name}：宽 {c['size'][0]} µm，高 {c['size'][1]} µm")
    for p, (way, rects) in c["pins"].items():
        print(f"  引脚 {p:<5}{way:<8}{len(rects)} 块，在 {'、'.join(dict.fromkeys(r[0] for r in rects))}")
    print(f"  不许布线的地方 {len(c['obs'])} 块，在 {'、'.join(dict.fromkeys(r[0] for r in c['obs']))}")


def cmd_rcx(layer: str) -> None:
    w, rows = rcx(layer)
    print(f"{layer}，线宽 {w:g} µm，下面只有衬底。文件里的电容和电阻只写一半，这里都乘了 2：")
    print(table(["线距 µm", "对两边的邻居 fF/µm", "其余 fF/µm", "合计", "电阻 Ω/µm"], [[f"{s:g}" if cc else "没有邻居", f"{2 * cc:.4f}", f"{2 * cf:.4f}", f"{2 * cc + 2 * cf:.4f}", f"{2 * r:.3f}"] for s, cc, cf, r in rows], 0))


def cmd_stack() -> None:
    h = magic()["height"]
    for n, (z, t) in sorted(h.items(), key=lambda x: -x[1][0]):
        print(f"  {n:<7}{z:7.3f} – {z + t:6.3f} µm，厚 {t:.3f}")


if __name__ == "__main__":
    a = sys.argv[1:] or ["lef"]
    sys.exit({"lef": cmd_lef, "cell": lambda: cmd_cell(a[1]), "rcx": lambda: cmd_rcx(a[1]), "stack": cmd_stack}[a[0]]())
