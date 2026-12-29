"""裁判自己也要考：故意弄坏几份网表，看每一位裁判抓不抓得住。

    python3 breaks.py            全部；最后一行 PASS 表示该抓的都抓住了，对的没有冤枉

每一处都是真会犯的错：两根线接反、少接一只触发器的复位、只在一种输入下才错、把有人在乎的当成没人在乎。
"""
from __future__ import annotations

import copy
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "lib")]
import cellnet as C  # noqa: E402
import compare as K  # noqa: E402
import crc  # noqa: E402
import decoder  # noqa: E402
import judge as J  # noqa: E402
import lfsr  # noqa: E402
import mod3  # noqa: E402
import pdks  # noqa: E402

rows: list[tuple[str, str, bool, bool, str]] = []


def expect(what: str, who: str, wrong: bool, got: tuple[bool, str]) -> None:
    """wrong：这一份是不是真的错了。got：裁判说的（对不对，理由）。"""
    rows.append((what, who, wrong, got[0], got[1]))
    fine = got[0] != wrong
    print(f"{'  ok  ' if fine else '  漏了'}  {what:<34}{who}：{'对' if got[0] else '不对'}。{got[1][:110]}", flush=True)


def swap(m: dict, kind: str, to: str = "", nth: int = 0) -> dict:
    """第 nth 个这种单元换成另一种；to 留空就把它的 A 脚改接到别处。"""
    m = copy.deepcopy(m)
    at = [i for i, c in m["cells"].items() if C.INFO[c["type"]]["base"] == kind]
    c = m["cells"][at[nth]]
    if to:
        c["type"] = pdks.full_of(C.PDK, to)
    else:
        first = next(q for q in m["ports"].values() if q["direction"] == "input")["bits"]
        c["connections"]["A"] = [next(b for b in first if b not in [x for (x,) in c["connections"].values()])]
    return m


def first(name: str) -> dict:
    return min(K.load(name)["new"], key=lambda r: r["area"])["net"]


def random_only(m: dict, f) -> tuple[bool, str]:
    bad = J.check(m, f)
    return bad is None, bad or "两万组随机输入全对"


def rare(m: dict, value: int) -> dict:
    """x 恰好等于这个数时，把 r[0] 取反：四十亿种输入里只错一种。"""
    n = C.Net("mod3", x=("input", 32), r=("output", 2))
    wire = dict(zip(m["ports"]["x"]["bits"], n.x))
    todo = dict(m["cells"])
    while todo:
        for i, c in list(todo.items()):
            s = pdks.short_of(C.PDK, c["type"])
            if all(c["connections"][q][0] in wire for q in C.INS[s]):
                out = getattr(n, s)(*[wire[c["connections"][q][0]] for q in C.INS[s]])
                out = out if isinstance(out, (tuple, list)) else [out]
                for q, w in zip(C.OUTS[s], out):
                    wire[c["connections"][q][0]] = w
                del todo[i]
    bits = [n.x[i] if value >> i & 1 else n.inv_1(n.x[i]) for i in range(32)]
    while len(bits) > 1:
        bits = [n.and4_1(*bits[i:i + 4]) if len(bits[i:i + 4]) == 4 else n.and2_0(*bits[i:i + 2]) for i in range(0, len(bits), 4)]
    r = [wire[b] for b in m["ports"]["r"]["bits"]]
    n.r[0], n.r[1] = n.xor2_1(r[0], bits[0]), r[1]
    return n.module()


def main() -> int:
    box = first("sbox")
    expect("S 盒，没有动过", "全部输入", False, K.every_byte(box))
    expect("S 盒，一个异或接错了线", "全部输入", True, K.every_byte(swap(box, "xor2", nth=3)))
    net = crc.shared_net(32, 5)
    f = K.crc_next(32)
    expect("CRC，没有动过", "单位向量", False, crc.linear_proof(net, f))
    expect("CRC，一个异或接错了线", "单位向量", True, crc.linear_proof(swap(net, "xor2", nth=70), f))
    expect("CRC，一个异或换成了与非", "单位向量", True, crc.linear_proof(swap(net, "xor2", "nand2_1", 70), f))
    m3 = mod3.hand()["neg6"]
    spec = lambda v: {"r": v["x"] % 3}
    sly = rare(m3, random.Random(3).getrandbits(32))
    expect("x % 3，没有动过", "全部输入", False, mod3.all_inputs(m3))
    expect("x % 3，四十亿种里错一种", "全部输入", True, mod3.all_inputs(sly))
    ok, say = random_only(sly, spec)
    print(f"        同一份交给抽查两万组的裁判，它说{'对' if ok else '不对'}。{say}")
    ring = first("tick")
    expect("计数器，没有动过", "转一整圈", False, lfsr.whole_ring(ring, 868))
    expect("计数器，圈的长度说错一个", "转一整圈", True, lfsr.whole_ring(ring, 867))
    loose = copy.deepcopy(ring)
    rst = loose["ports"]["rst"]["bits"][0]
    q = next(c for c in loose["cells"].values() if C.INFO[c["type"]]["kind"] == "comb" and rst in [b for (b,) in c["connections"].values()])
    pin = next(p for p, (b,) in q["connections"].items() if b == rst)
    low = next(x for x in loose["cells"].values() if C.INFO[x["type"]]["kind"] == "ff")["connections"]["Q"]
    q["connections"][pin] = list(low)
    expect("计数器，有一处没有接复位", "转一整圈", True, lfsr.whole_ring(loose, 868))
    d = decoder.SIDES["new"][1]
    net = J.tool("decoder_break", [*decoder.PKG, d], "decoder", "area", 5000)
    expect("译码器，省过的那份", "view", False, decoder.same_view(net))
    b = C.ROOT / "asic/hand/build/structure/decoder_break.sv"
    b.parent.mkdir(parents=True, exist_ok=True)
    b.write_text((C.ROOT / d).read_text(encoding="utf-8").replace("ctrl.mem_we   = op5 & ~op4 & ~op6;", "ctrl.mem_we   = op5 & ~op4;"), encoding="utf-8")
    net = J.tool("decoder_break", [*decoder.PKG, str(b.relative_to(C.ROOT))], "decoder", "area", 5000)
    expect("译码器，跳转和分支也写存储器", "view", True, decoder.same_view(net))
    bad = [r for r in rows if r[2] == r[3]]
    print(f"{'FAIL' if bad else 'PASS'}  {sum(r[2] for r in rows)} 份错的，抓住 {sum(r[2] and not r[3] for r in rows)} 份；{sum(not r[2] for r in rows)} 份对的，一份没有冤枉" if not bad else f"FAIL  {len(bad)} 处判错了")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
