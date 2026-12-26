"""网表：一张零件表，加上“哪几只引脚连在一起”。原理图画得再漂亮，机器看见的只有这些。

两种文件都读得懂：KiCad 导出的 .net；自己手写的纯文字，一行一个器件（练习用它）：
    U6   TLV75712PDBV   1=+5V 2=GND 3=+5V 4=- 5=+1V2        等号右边是网络名，- 是故意空着
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent / "flow"))
from lib import netlist  # noqa: E402  只用它读文件的那几行，不需要 KiCad

G1 = HERE.parent / "g1" / "out" / "g1.net"
UNIT = {"p": 1e-12, "n": 1e-9, "u": 1e-6, "m": 1e-3, "": 1.0, "R": 1.0, "k": 1e3, "M": 1e6}


def number(text):
    """4.7u -> 4.7e-6，10k -> 10000，4k7 -> 4700。看不懂的返回 None。"""
    m = re.match(r"(\d+(?:\.\d+)?)([pnumRkM]?)(\d*)", text)
    if not m:
        return None
    return float(m[1] + ("." + m[3] if m[3] else "")) * UNIT[m[2]]


class Part:
    def __init__(self, ref, value, pins):
        self.ref, self.value, self.pins = ref, value, pins          # pins：引脚号 -> 网络名，空着的是 ""
        self.kind = re.match(r"[A-Z]+", ref)[0]                     # 位号开头的字母：R 电阻，C 电容……
        self.size = number(value)

    def ends(self):
        return {n for n in self.pins.values() if n}


class Board:
    def __init__(self, parts):
        self.parts = {p.ref: p for p in parts}
        self.nets = {}
        for p in parts:
            for n, net in p.pins.items():
                if net:
                    self.nets.setdefault(net, []).append((p.ref, n))

    def net(self, pin):
        """U1.5 -> +1V2。没有这个器件，或者脚空着，都是空字符串。"""
        ref, n = pin.split(".")
        return self.parts[ref].pins.get(n, "") if ref in self.parts else ""

    def on(self, net, kind=""):
        """接在这个网络上的 (器件, 引脚号)。"""
        return [(self.parts[r], n) for r, n in self.nets.get(net, ()) if self.parts[r].kind.startswith(kind)]

    def between(self, kind, a, b):
        """一头在 a、一头在 b 的器件，比如两根线之间的全部电容。"""
        return [p for p, _ in self.on(a, kind) if p.kind == kind and p.ends() == {a, b}] if a and b else []

    # 把板子改一改，得到另一块板
    def changed(self, only=(), without=(), swap=(), cut=(), edit=()):
        """edit 的写法：R50=10k 换一个值，R7.1=+5V 把一只脚改接到别的网络。"""
        edits = [e.split("=", 1) for e in edit]
        lost = [r for r in (*only, *without, *(e[0] for e in edits if "." not in e[0])) if r not in self.parts]
        lost += [p for p in (*swap, *cut, *(e[0] for e in edits if "." in e[0])) if p.split(".")[-1] not in self.parts.get(p.split(".")[0], Part("X", "", {})).pins]
        if lost:
            raise SystemExit(f"网表里没有 {' '.join(lost)}")
        parts = {r: Part(p.ref, p.value, dict(p.pins)) for r, p in self.parts.items()
                 if (not only or r in only) and r not in without}
        for a, b in zip(swap[::2], swap[1::2]):
            (ra, na), (rb, nb) = a.split("."), b.split(".")
            parts[ra].pins[na], parts[rb].pins[nb] = parts[rb].pins[nb], parts[ra].pins[na]
        for pin in cut:
            ref, n = pin.split(".")
            parts[ref].pins[n] = ""
        for what, new in edits:
            ref, _, n = what.partition(".")
            if n:
                parts[ref].pins[n] = new
            else:
                parts[ref] = Part(ref, new, parts[ref].pins)
        return Board(list(parts.values()))

    def text(self):
        """写成纯文字的格式。"""
        wide = max(len(p.value) for p in self.parts.values())
        return "\n".join(f"{p.ref:<4} {p.value.replace(' ', '_'):<{wide}} "
                         + " ".join(f"{n}={net or '-'}" for n, net in p.pins.items()) for p in self.parts.values()) + "\n"


def load(path=G1):
    path = Path(path)
    if not path.exists():
        raise SystemExit(f"没有这个文件：{path}")
    if path.suffix != ".net":
        rows = []
        for k, row in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            words = row.split("//")[0].split()
            if words and row[0] in " \t" and rows:              # 缩进的行，接着上一个器件写
                rows[-1][1] += words
            elif words:
                rows.append([k, words])
        parts = []
        for k, (ref, *rest) in rows:
            if not re.match(r"[A-Z]+\d+$", ref) or len(rest) < 2 or any("=" not in w for w in rest[1:]):
                raise SystemExit(f"{path.name} 第 {k} 行看不懂：{ref} {' '.join(rest)}")
            pins = dict(w.split("=", 1) for w in rest[1:])
            parts.append(Part(ref, rest[0].replace("_", " "), {n: "" if net == "-" else net for n, net in pins.items()}))
        return Board(parts)
    comps, nets = netlist.read(path)
    pins = {ref: {} for ref in comps}
    for name, ends in nets.items():
        for end in ends:
            ref, n = end.split(".", 1)
            pins[ref][n] = "" if name.startswith("unconnected-") else netlist.plain(name)
    order = lambda n: (0, int(n), "") if n.isdigit() else (1, 0, n)                        # noqa: E731
    refs = sorted(comps, key=lambda r: (re.match(r"[A-Z]+", r)[0], int(re.sub(r"\D", "", r) or 0)))
    return Board([Part(r, comps[r].value, {n: pins[r][n] for n in sorted(pins[r], key=order)}) for r in refs])
