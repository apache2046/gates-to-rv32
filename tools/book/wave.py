"""VCD → SVG 波形图。书里的每一张波形都是这个模块从真实的仿真转储画出来的。

    vcd = Vcd(path)
    svg, data = render(vcd, "clk rst en q:dec", t0=0, t1=120, marks=[(45, "采样沿")])

行的写法（空格隔开）：  路径[=显示名][:格式]
    格式：bit（1 位的默认） · clk · hex（总线的默认） · dec · sdec · bin · asc · enum=A/B/C（数值 → 名字） · hi（用警示色画）
    --标题  开始一组
data 给页面上的光标用：每一行在每个时刻的取值。
"""
from __future__ import annotations

import re
from bisect import bisect_right
from dataclasses import dataclass, field
from html import escape
from pathlib import Path

UNIT_FS = {"fs": 1, "ps": 10**3, "ns": 10**6, "us": 10**9, "ms": 10**12, "s": 10**15}


@dataclass
class Sig:
    name: str
    width: int
    times: list[int] = field(default_factory=list)
    vals: list[str] = field(default_factory=list)

    def at(self, t: int) -> str:
        i = bisect_right(self.times, t) - 1
        return self.vals[i] if i >= 0 else "x" * self.width

    def segments(self, t0: int, t1: int) -> list[tuple[int, int, str]]:
        """(start, end, value) pieces covering [t0, t1], merged where the value repeats."""
        out: list[tuple[int, int, str]] = []
        i = max(bisect_right(self.times, t0) - 1, 0)
        cur_t, cur_v = t0, self.at(t0)
        for j in range(i + 1, len(self.times)):
            t = self.times[j]
            if t >= t1:
                break
            if t <= t0 or self.vals[j] == cur_v:
                cur_v = self.vals[j] if t <= t0 else cur_v
                continue
            out.append((cur_t, t, cur_v))
            cur_t, cur_v = t, self.vals[j]
        out.append((cur_t, t1, cur_v))
        return out


class Vcd:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.sigs: dict[str, Sig] = {}
        self.tick_fs = 1000
        self.end = 0
        self._parse(self.path.read_text(encoding="utf-8", errors="replace"))

    def _parse(self, text: str) -> None:
        head, _, body = text.partition("$enddefinitions")
        by_id: dict[str, Sig] = {}
        scope: list[str] = []
        for m in re.finditer(r"\$(\w+)\s+(.*?)\s*\$end", head, re.S):
            kind, arg = m.group(1), m.group(2)
            if kind == "timescale":
                tm = re.match(r"\s*(\d+)\s*(\w+)", arg)
                self.tick_fs = int(tm.group(1)) * UNIT_FS[tm.group(2)]
            elif kind == "scope":
                scope.append(arg.split()[1])
            elif kind == "upscope":
                scope.pop()
            elif kind == "var":
                parts = arg.split()
                width, ident, name = int(parts[1]), parts[2], parts[3]
                sig = by_id.get(ident)
                if sig is None:
                    sig = by_id[ident] = Sig(name, width)
                self.sigs[".".join(scope + [name])] = sig
        t = 0
        for tok in body.split("$end", 1)[1].split("\n"):
            tok = tok.strip()
            if not tok or tok.startswith("$"):
                continue
            c = tok[0]
            if c == "#":
                t = int(tok[1:])
                self.end = max(self.end, t)
            elif c in "01xXzZ":
                self._put(by_id, tok[1:], t, c.lower())
            elif c in "bB":
                val, ident = tok[1:].split()
                self._put(by_id, ident, t, val.lower())
            # real / string changes are ignored

    @staticmethod
    def _put(by_id: dict[str, Sig], ident: str, t: int, val: str) -> None:
        sig = by_id.get(ident)
        if sig is None:
            return
        if len(val) < sig.width:  # VCD drops leading digits: extend with 0, or with x / z
            val = (val[0] if val[0] in "xz" else "0") * (sig.width - len(val)) + val
        if sig.times and sig.times[-1] == t:
            sig.vals[-1] = val
        else:
            sig.times.append(t)
            sig.vals.append(val)

    def get(self, name: str) -> Sig:
        if name in self.sigs:
            return self.sigs[name]
        hits = [k for k in self.sigs if k.endswith("." + name)]
        if not hits:
            raise KeyError(f"{self.path.name}: 没有信号 {name}（共 {len(self.sigs)} 个）")
        hits.sort(key=lambda k: (k.count("."), len(k)))
        return self.sigs[hits[0]]

    def edges(self, name: str, t0: int, t1: int, rising: bool = True) -> list[int]:
        sig = self.get(name)
        want = "1" if rising else "0"
        out = []
        for i in range(1, len(sig.times)):
            if t0 <= sig.times[i] <= t1 and sig.vals[i] == want and sig.vals[i - 1] != want:
                out.append(sig.times[i])
        if sig.times and t0 <= sig.times[0] <= t1 and sig.vals[0] == want and rising and sig.times[0] > 0:
            out.insert(0, sig.times[0])
        return out


def fmt_value(val: str, fmt: str, enum: list[str] | None = None) -> str:
    if "x" in val or "z" in val:
        if set(val) == {"x"}:
            return "x"
        if set(val) == {"z"}:
            return "z"
        if fmt in ("hex", ""):
            pad = val.rjust((len(val) + 3) // 4 * 4, "0")
            digs = []
            for i in range(0, len(pad), 4):
                nib = pad[i:i + 4]
                digs.append("x" if "x" in nib else "z" if "z" in nib else f"{int(nib, 2):x}")
            return "".join(digs)
        return val if fmt == "bin" else "x"
    n = int(val, 2)
    if enum is not None:
        return enum[n] if n < len(enum) else f"?{n}"
    if fmt == "dec":
        return str(n)
    if fmt == "sdec":
        return str(n - (1 << len(val)) if val[0] == "1" else n)
    if fmt == "bin":
        return val
    if fmt == "asc":
        return chr(n) if 32 <= n < 127 else f"\\x{n:02x}"
    return f"{n:0{(len(val) + 3) // 4}x}"


def text_w(s: str, px: float = 7.0) -> float:
    return sum(px * (1.75 if ord(ch) > 0x2e80 else 1.0) for ch in s)


@dataclass
class Row:
    path: str
    label: str
    fmt: str = ""
    enum: list[str] | None = None
    group: bool = False
    hot: bool = False


def parse_rows(spec: str) -> list[Row]:
    rows = []
    for item in spec.split():
        if item.startswith("--"):
            rows.append(Row("", item[2:].replace("_", " "), group=True))
            continue
        path, fmt, enum, hot = item, "", None, False
        if ":" in item:
            path, _, tail = item.partition(":")
            for part in tail.split(":"):
                if part.startswith("enum="):
                    enum = part[5:].split("/")
                elif part == "hi":
                    hot = True
                else:
                    fmt = part
        label = path.rsplit(".", 1)[-1]
        if "=" in path:
            path, _, label = path.partition("=")
        rows.append(Row(path, label, fmt, enum, hot=hot))
    return rows


def nice_step(span: float, target: int = 10) -> float:
    raw = span / target
    mag = 10 ** len(str(int(raw))) / 10 if raw >= 1 else 1
    for k in (1, 2, 2.5, 5, 10):
        if raw <= k * mag:
            return k * mag
    return 10 * mag


def render(vcd: Vcd, rows: str | list[Row], t0: float, t1: float, *, unit: str = "ns", width: int = 820,
           marks: list[tuple[float, str]] | None = None, bands: list[tuple[float, float, str]] | None = None,
           edges: str | None = None, cycles: bool = False, tick: float | None = None, row_h: int = 30,
           cyc_label: str = "周期", axis: bool = True) -> tuple[str, dict]:
    """画 vcd 里 t0 到 t1（单位 unit）之间的若干行。

    axis=False 不标时间（求解器给的反例只有步数，没有纳秒）；cycles=True 在图下给时钟周期编号，叫作 cyc_label。"""
    if isinstance(rows, str):
        rows = parse_rows(rows)
    k = UNIT_FS[unit] // vcd.tick_fs if UNIT_FS[unit] >= vcd.tick_fs else 1
    a, b = int(t0 * k), int(t1 * k)
    gutter = max(64, int(max(text_w(r.label, 7.4) for r in rows)) + 30)
    plot_w = width - gutter - 14
    top = 30 + (22 if marks else 0)
    n_rows = len(rows)
    bottom = top + n_rows * row_h + 2          # lower end of the plot area
    band_labels = any(txt.lstrip("~") for _, _, txt in bands or [])
    height = bottom + (22 if cycles else 8) + (16 if band_labels else 0)
    sx = plot_w / (b - a)

    def X(t: float) -> float:
        return round(gutter + (t - a) * sx, 2)

    o: list[str] = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img">']
    # time axis
    step = tick or nice_step(t1 - t0)
    n0 = int(-(-t0 // step))
    t = n0 * step
    while t <= t1 + 1e-9:
        x = X(t * k)
        o.append(f'<line class="w-grid" x1="{x}" y1="{top - 6}" x2="{x}" y2="{bottom}"/>')
        lab = f"{t:g}"
        if axis:
            o.append(f'<text class="w-tick" x="{x}" y="{top - 11}" text-anchor="middle">{lab}</text>')
        t += step
    if axis:
        # the unit sits left of the first tick label; a wide first label (t0 = 1220) pushes it further out
        first_half = len(f"{n0 * step:g}") * 3.4 if abs(n0 * step - t0) < 1e-9 else 0
        o.append(f'<text class="w-tick" x="{round(gutter - max(8, first_half + 5), 1)}" y="{top - 11}" text-anchor="end">{unit}</text>')
    edge_ts = vcd.edges(edges, a, b) if edges else []
    for i, te in enumerate(edge_ts):
        x = X(te)
        o.append(f'<line class="w-edge" x1="{x}" y1="{top - 2}" x2="{x}" y2="{bottom}"/>')
    if cycles and len(edge_ts) > 1:
        # number the clock periods: period i runs from rising edge i to the next one
        for i in range(len(edge_ts)):
            x0 = X(edge_ts[i])
            x1 = X(edge_ts[i + 1]) if i + 1 < len(edge_ts) else X(b)
            if x1 - x0 > 16:
                o.append(f'<text class="w-sub" x="{round((x0 + x1) / 2, 2)}" y="{bottom + 14}" text-anchor="middle">{i + 1}</text>')
        o.append(f'<text class="w-sub" x="{gutter - 12}" y="{bottom + 14}" text-anchor="end">{escape(cyc_label)}</text>')
    for (ba, bb, txt) in bands or []:
        if txt.startswith("~"):      # label only: thin separators instead of a filled band
            for xb_ in (X(ba * k), X(bb * k)):
                o.append(f'<line class="w-sep" x1="{xb_}" y1="{top - 4}" x2="{xb_}" y2="{bottom + (14 if band_labels else 0)}"/>')
        else:
            o.append(f'<rect class="w-band" x="{X(ba * k)}" y="{top - 4}" width="{round((bb - ba) * k * sx, 2)}" height="{n_rows * row_h + 6}"/>')

    # value labels are drawn last (above the mark lines) and step aside when a mark crosses them
    labels: list[str] = []
    mark_xs = [X(tm * k) for tm, _ in marks or []]

    def place(xa: float, xb: float, tw: float) -> float:
        c = (xa + xb) / 2
        for mx in mark_xs:
            if abs(c - mx) < tw / 2 + 4:
                if mx + 6 + tw <= xb - 3:
                    return round(mx + 6 + tw / 2, 2)
                if mx - 6 - tw >= xa + 3:
                    return round(mx - 6 - tw / 2, 2)
        return round(c, 2)

    cursor: list[dict] = []
    for r_i, row in enumerate(rows):
        y = top + r_i * row_h
        mid = y + row_h / 2
        if row.group:
            o.append(f'<text class="w-group" x="8" y="{mid + 4}">{escape(row.label)}</text>')
            o.append(f'<line class="w-grid" x1="{gutter}" y1="{mid}" x2="{width - 14}" y2="{mid}"/>')
            continue
        sig = vcd.get(row.path)
        if r_i % 2 == 0:
            o.append(f'<rect class="w-row" x="0" y="{y}" width="{width}" height="{row_h}"/>')
        o.append(f'<text class="w-name" x="{gutter - 12}" y="{mid + 4}" text-anchor="end">{escape(row.label)}</text>')
        hi, lo = y + 6, y + row_h - 6
        segs = sig.segments(a, b)
        is_bit = sig.width == 1 and row.fmt in ("", "bit", "clk") and row.enum is None
        cursor.append({"n": row.label, "y": mid, "s": [[round(X(sa), 1), v if is_bit else fmt_value(v, row.fmt, row.enum)] for sa, _, v in segs]})
        if is_bit:
            clk = row.fmt == "clk" or (row.fmt == "" and re.search(r"(^|[._])(clk|clock)$", row.path))
            cls = "w-bit" + (" w-clk" if clk else "") + (" w-hl" if row.hot else "")
            pts: list[str] = []
            prev = None
            for (sa, sb, v) in segs:
                xa, xb = X(sa), X(sb)
                if v in ("x", "z"):
                    if pts:
                        o.append(f'<polyline class="{cls}" points="{" ".join(pts)}"/>')
                        pts = []
                    if v == "x":
                        o.append(f'<rect class="w-x" x="{xa}" y="{hi}" width="{round(xb - xa, 2)}" height="{lo - hi}"/>')
                        if xb - xa > 14:
                            o.append(f'<text class="w-xt" x="{(xa + xb) / 2}" y="{mid + 4}">x</text>')
                    else:
                        o.append(f'<line class="w-z" x1="{xa}" y1="{mid}" x2="{xb}" y2="{mid}"/>')
                    prev = None
                    continue
                yv = hi if v == "1" else lo
                if v == "1":
                    o.append(f'<rect class="{"w-clkfill" if clk else "w-bitfill"}" x="{xa}" y="{hi}" width="{round(xb - xa, 2)}" height="{lo - hi}"/>')
                if prev is not None and prev != yv:
                    pts.append(f"{xa},{yv}")
                elif not pts:
                    pts.append(f"{xa},{yv}")
                pts.append(f"{xb},{yv}")
                prev = yv
            if pts:
                o.append(f'<polyline class="{cls}" points="{" ".join(pts)}"/>')
        else:
            sl = 3.5
            for (sa, sb, v) in segs:
                xa, xb = X(sa), X(sb)
                w = xb - xa
                s = min(sl, w / 2)
                left_open = sa == a
                pa = f"{xa},{hi} " if left_open else f"{xa},{mid} {xa + s},{hi} "
                pe = f"{xb},{hi} {xb},{lo} " if sb == b else f"{xb - s},{hi} {xb},{mid} {xb - s},{lo} "
                pz = f"{xa},{lo}" if left_open else f"{xa + s},{lo}"
                unknown = set(v) <= {"x"}
                cls = "w-x" if "x" in v else "w-bus"
                o.append(f'<polygon class="{cls}" points="{pa}{pe}{pz}"/>')
                if set(v) <= {"z"}:
                    o.append(f'<line class="w-z" x1="{xa}" y1="{mid}" x2="{xb}" y2="{mid}"/>')
                txt = fmt_value(v, row.fmt, row.enum)
                if text_w(txt) + 6 <= w:
                    labels.append(f'<text class="{"w-xt" if unknown else "w-val"}" x="{place(xa, xb, text_w(txt))}" y="{mid + 4}">{escape(txt)}</text>')
                elif w > 16:
                    keep = max(int((w - 10) / 7) - 1, 1)
                    # an address or a word says more in its low digits than in its leading zeros
                    tail = row.fmt in ("", "hex") and row.enum is None
                    cut = "…" + txt[-keep:] if tail else txt[:keep] + "…"
                    labels.append(f'<text class="w-val" x="{round((xa + xb) / 2, 2)}" y="{mid + 4}">{escape(cut)}</text>')
    for (tm, txt) in marks or []:
        # the label sits in its own row above the time axis
        x = X(tm * k)
        # two pieces, so the line does not strike through a tick label at the same time
        o.append(f'<line class="w-mark" x1="{x}" y1="17" x2="{x}" y2="{top - 22}"/>')
        o.append(f'<line class="w-mark" x1="{x}" y1="{top - 6}" x2="{x}" y2="{bottom}"/>')
        anchor, dx = ("end", -6) if x + 6 + text_w(txt, 6.6) > width - 4 else ("start", 6)
        o.append(f'<text class="w-markt" x="{x + dx}" y="13" text-anchor="{anchor}">{escape(txt)}</text>')
    for (ba, bb, txt) in bands or []:
        if txt.lstrip("~"):          # band names get their own strip under the plot (below the cycle numbers)
            o.append(f'<text class="w-bandt" x="{round((X(ba * k) + X(bb * k)) / 2, 2)}" y="{bottom + (28 if cycles else 14)}" text-anchor="middle">{escape(txt.lstrip("~"))}</text>')
    o.extend(labels)
    o.append("</svg>")
    data = {"g": gutter, "w": plot_w, "a": t0, "b": t1, "u": unit if axis else "", "W": width, "t": top - 6, "e": bottom, "r": cursor}
    return "".join(o), data
