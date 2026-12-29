"""寄存器堆的网表，一个单元一个单元搭出来：32 个字、每个字 32 位、两个读口、一个写口，x0 不占存储。

    m, where = build(store="aoi", read="oai", write="low")
    where[实例] = {"role": 它是干什么的, "w": 第几个字, "b": 第几位, "p": 第几个读口}        摆放程序靠它排坐标

三样东西可以换：
  store   一位用什么存       dlx  库里的锁存器 dlxtp_1（12 格）
                              aoi  两个 a21oi_1 互相咬住（4 + 4 格）：q = !(dn·g | n)，n = !(d·g | q)
  read    怎么读出来         mux4 四选一搭成的树   nand 与非门   a22 / a222 与或非门   oai 或与非门，选择线低有效   tri 三态反相器共用一根位线
  write   什么时候开锁存器   low  clk 为低时开：写数据直接来自触发器、整个周期不变时用；周期末尾读口已经看得到新值，等于自带旁路（BYPASS = 1）
                              high clk 为高时开：写数据、写地址先在一排主锁存器里过一下；从外面看和触发器版（BYPASS = 0）一模一样
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
import cellnet as C  # noqa: E402

W, B = 32, 32                                                          # 字数，每个字几位

# 各处用多大的单元。每一位、每个字都一样，所以只有这几个旋钮。g 是每个字最后推写脉冲的那个门，可以写成两级，如 "nand2_2+inv_8"
SIZE = {"wl": "or2_4", "sel": "and2_4", "g": "and2_4", "grp": "nor2_1", "whn": "nand4_1", "d": "inv_2", "din": "dlygate4sd3_1", "out": "buf_2", "ainv": "inv_2",
        "hin": "nand3_1", "lon": "nand2_2", "hi": "and3_1", "lo": "and2_2"}


class Regfile(C.Net):
    def __init__(self, store: str, read: str, write: str, size: dict):
        super().__init__("rf_hand", clk=("input", 1), we=("input", 1), waddr=("input", 5), wdata=("input", B), raddr1=("input", 5), rdata1=("output", B), raddr2=("input", 5), rdata2=("output", B))
        self.kind, self.sz, self.where = (store, read, write), {**SIZE, **size}, {}
        self.g = [None] * W                                             # 每个字的写脉冲
        self.q = [[None] * B for _ in range(W)]                         # 存的值；qn 是它的反（aoi 自带，dlx 没有）
        self.qn = [[None] * B for _ in range(W)]

    def put(self, short: str, role: str, *ins, w: int = -1, b: int = -1, p: int = -1, k: int = 0, out=None):
        name = role + "".join(f"_{t}{v}" for t, v in (("w", w), ("b", b), ("p", p), ("k", k)) if v >= 0 and (t != "k" or v))
        self.where[name] = {"role": role, "w": w, "b": b, "p": p, "k": k}
        return self.cell(short, *ins, name=name, out=out)

    # ── 译码 ──
    def true_false(self, bits: list, tag: str, p: int = -1) -> list[tuple]:
        """每一位地址备好正反两根线。"""
        out = []
        for i, a in enumerate(bits):
            n = self.put(self.sz["ainv"], f"{tag}n", a, k=i + 1, p=p)
            out.append((n, self.put(self.sz["ainv"], f"{tag}t", n, k=i + 1, p=p)))
        return out

    def word_lines(self, p: int, addr: list) -> list:
        """读口 p 的 32 根选择线。oai 读法要低有效的，别的要高有效的。
        先译两小段：高三位八根，每根只管挨着的四个字；低两位四根，从上通到下。反过来分（四根加八根）门数差不多，可是竖着的长线多一倍，边上那一列布不通。"""
        t = self.true_false(addr, "ra", p)
        low = self.kind[1] == "oai"
        hi = [self.put(self.sz["hin" if low else "hi"], "rhi", t[4][h >> 2], t[3][h >> 1 & 1], t[2][h & 1], p=p, k=h + 1) for h in range(8)]
        lo = [self.put(self.sz["lon" if low else "lo"], "rlo", t[1][x >> 1], t[0][x & 1], p=p, k=x + 1) for x in range(4)]
        first = 0 if self.kind[1] == "tri" else 1                       # 三态位线不能没有人驱动，所以 x0 也要一根选择线
        return [self.put(self.sz["wl" if low else "sel"], "wl", hi[w >> 2], lo[w & 3], w=w, p=p) if w >= first else None for w in range(W)]

    def select_lines(self, p: int, addr: list) -> list[list]:
        """mux4 树的选择线：低两位要推 256 只脚，分成四份，每份管八位；高三位一份就够。"""
        out = [[None] * 5 for _ in range(4)]
        for i, a in enumerate(addr):
            first = self.put("buf_4" if i < 2 else "buf_2", "ra", a, k=i + 1, p=p)
            for g in range(4):
                out[g][i] = self.put("buf_8", "rab", first, k=4 * i + g + 1, p=p) if i < 4 and (i < 2 or g % 2 == 0) else out[g - 1][i] if i < 4 else first
        return out

    def write_side(self) -> tuple[list, list]:
        """写脉冲和两根数据线。返回 (d, dn)，每一位一对。"""
        clk, we, wa, wd = self.clk[0], self.we[0], list(self.waddr), list(self.wdata)
        if self.kind[2] == "high":                                      # 主锁存器：clk 为低时透明，clk 一升就关上
            we = self.put("dlxtn_1", "mwe", *self.order("dlxtn_1", D=we, GATE_N=clk))
            wa = [self.put("dlxtn_1", "mwa", *self.order("dlxtn_1", D=a, GATE_N=clk), k=i + 1) for i, a in enumerate(wa)]
            clk = self.put("inv_4", "wck", clk)
        t = self.true_false(wa, "wa")
        lo = [self.put(self.sz["lo"], "wlo", t[1][x >> 1], t[0][x & 1], k=x + 1) for x in range(4)]
        for h in range(8):
            n = self.put(self.sz["whn"], "whn", we, t[4][h >> 2], t[3][h >> 1 & 1], t[2][h & 1], k=h + 1)
            grp = self.put(self.sz["grp"], "grp", clk, n, k=h + 1)      # 这一组四个字的写脉冲：地址和使能稳住以后，只有时钟能让它动
            for w in range(max(1, 4 * h), 4 * h + 4):
                one, *two = self.sz["g"].split("+")
                self.g[w] = self.put(one, "g", grp, lo[w & 3], w=w)
                if two:
                    self.g[w] = self.put(two[0], "gi", self.g[w], w=w)
        d, dn = [], []
        for b in range(B):
            if self.kind[2] == "high":
                x = self.put("inv_1", "min", wd[b], b=b)
                m, mn = self.wire(), self.wire()                        # clk 为低时 m = !wdata、mn = wdata；clk 为高时互相咬住
                self.put("o21ai_1", "ma", self.clk[0], wd[b], mn, b=b, out=m)
                self.put("o21ai_1", "mb", self.clk[0], x, m, b=b, out=mn)
                d.append(self.put(self.sz["d"], "d", m, b=b))
                dn.append(self.put(self.sz["d"], "dn", mn, b=b))
            else:
                if self.sz.get("din"):                                  # 让新数据晚一点到，等上一个写脉冲先关掉
                    wd[b] = self.put(self.sz["din"], "din", wd[b], b=b)
                dn.append(self.put(self.sz["d"], "dn", wd[b], b=b))
                d.append(self.put(self.sz["d"], "d", dn[b], b=b))
        return d, dn

    @staticmethod
    def order(cell: str, **pins) -> list:
        return [pins[p] for p in C.INS[cell]]

    # ── 存储 ──
    def bit(self, w: int, b: int, d: int, dn: int) -> None:
        if self.kind[0] == "aoi":
            q, n = self.wire(), self.wire()
            self.put("a21oi_1", "n", d, self.g[w], q, w=w, b=b, out=n)
            self.put("a21oi_1", "q", dn, self.g[w], n, w=w, b=b, out=q)
            self.q[w][b], self.qn[w][b] = q, n
        else:                                                           # 要反相的读法，就把反相的数存进去
            x = self.put("dlxtp_1", "q", *self.order("dlxtp_1", D=dn if self.kind[1] in ("oai", "tri") else d, GATE=self.g[w]), w=w, b=b)
            (self.qn if self.kind[1] in ("oai", "tri") else self.q)[w][b] = x

    # ── 读口 ──
    def read(self, p: int, b: int, s: list, addr: list) -> int:
        kind, q, n = self.kind[1], [self.q[w][b] for w in range(W)], [self.qn[w][b] for w in range(W)]
        put = lambda c, r, *i, k, out=None: self.put(c, r, *i, b=b, p=p, k=k, out=out)
        if kind == "oai":                                               # 八个字一组：选中的那个字存 1，这一组就是 1；没有选中的一律是 0
            grp = []
            for h in range(4):
                y = [put("o22ai_1", "r1", s[w], n[w], s[w + 1], n[w + 1], k=w // 2 + 1) if w else put("nor2_1", "r1", s[1], n[1], k=1) for w in range(8 * h, 8 * h + 8, 2)]
                grp.append(put("nor4_1", "r2", *y, k=h + 1))
            return put(self.sz["out"], "out", put("nand4_1", "r3", *grp, k=0), k=0)
        if kind == "a222":                                              # 三个字一个门，十二个字一组
            y = [put("a222oi_1", "r1", *(x for w in range(a, a + 3) for x in (s[w], q[w])), k=a + 1) for a in range(1, 31, 3)] + [put("nand2_1", "r1", s[31], q[31], k=32)]
            z = [put("nand4_1", "r2", *y[:4], k=1), put("nand4_1", "r2", *y[4:8], k=2), put("nand3_1", "r2", *y[8:], k=3)]
            return put("or3_2", "r3", *z, k=0)
        if kind in ("nand", "a22"):
            if kind == "a22":
                y = [put("nand2_1", "r1", s[1], q[1], k=1)] + [put("a22oi_1", "r1", s[w], q[w], s[w + 1], q[w + 1], k=w // 2 + 1) for w in range(2, W, 2)]
            else:
                y = [put("nand2_1", "r1", s[w], q[w], k=w) for w in range(1, W)]
            z = [put(f"nand{len(y[i:i + 4])}_1", "r2", *y[i:i + 4], k=i // 4 + 1) for i in range(0, len(y), 4)]
            if len(z) == 4:
                return put("or4_2", "r3", *z, k=0)
            return put("nand2_2", "r4", put("nor4_1", "r3", *z[:4], k=1), put("nor4_1", "r3", *z[4:], k=2), k=0)
        if kind == "tri":                                               # 32 个三态反相器共用一根位线，谁被选中谁说话；x0 也占一个，输入接 1
            line = self.wire()
            for w in range(W):
                put("einvp_1", "r1", *self.order("einvp_1", A=n[w] if w else "1", TE=s[w]), k=w + 1, out=line)
            return put("buf_2", "out", line, k=0)
        t = addr[b // 8]                                                # mux4：每一级的选择线在外面放大过，八位共用一份
        y = [q[w] if w else "0" for w in range(W)]
        y = [put("mux4_2", "r1", *self.order("mux4_2", A0=y[i], A1=y[i + 1], A2=y[i + 2], A3=y[i + 3], S0=t[0], S1=t[1]), k=i // 4 + 1) for i in range(0, 32, 4)]
        y = [put("mux4_2", "r2", *self.order("mux4_2", A0=y[i], A1=y[i + 1], A2=y[i + 2], A3=y[i + 3], S0=t[2], S1=t[3]), k=i // 4 + 1) for i in (0, 4)]
        return put("mux2_2", "r3", *self.order("mux2_2", A0=y[0], A1=y[1], S=t[4]), k=0)


def build(store: str = "aoi", read: str = "oai", write: str = "low", **size) -> tuple[dict, dict]:
    n = Regfile(store, read, write, size)
    d, dn = n.write_side()
    for w in range(1, W):
        for b in range(B):
            n.bit(w, b, d[b], dn[b])
    for p, (addr, data) in enumerate(((n.raddr1, n.rdata1), (n.raddr2, n.rdata2))):
        s = n.word_lines(p, addr) if read != "mux4" else None
        if read == "mux4":
            addr = n.select_lines(p, addr)
        for b in range(B):
            data[b] = n.read(p, b, s, addr)
    m = n.module()
    m["netnames"].update({f"regs[{w}]": {"bits": n.q[w] if store == "aoi" or n.q[w][0] is not None else n.qn[w], "hide_name": 0} for w in range(1, W)})
    return m, n.where


def cut(m: dict) -> dict:
    """算时序用的一份：两个咬在一起的门是一个环，把“反馈回 q 那个门”的一只脚松开。读口接在 n 上，写 0 时要走 dn → q → n，这条最慢的路还在，环没有了。"""
    m2 = {**m, "cells": {i: {"type": c["type"], "connections": dict(c["connections"])} for i, c in m["cells"].items()}}
    top = max([b for c in m["cells"].values() for (b,) in c["connections"].values() if isinstance(b, int)]) + 1
    load = {}
    for i, c in m2["cells"].items():
        if i.startswith(("q_w", "mb_b")):
            pin = "B1"
            b, = c["connections"][pin]
            load[b] = load.get(b, 0) + next(q["capacitance"] for q in C.INFO[c["type"]]["pins"] if q["name"] == pin)
            c["connections"][pin], top = [top], top + 1
    m2["cut"] = load                                                    # 松开的脚还要算电容
    return m2


def ports(m: dict) -> float:
    """两个读口（连同选择线）占多少面积。"""
    return sum(C.INFO[c["type"]]["area"] for i, c in m["cells"].items() if i.split("_")[0] in ("r1", "r2", "r3", "r4", "out", "ra", "rab", "ran", "rat", "rhi", "rlo", "wl"))


if __name__ == "__main__":
    import rf_time
    print("存储    读口    单元   面积 µm²  两个读口 µm²  摊到每一位（格）  读延迟 ns（没有算连线）")
    for store in ("dlx", "aoi"):
        for read in ("mux4", "tri", "nand", "a22", "a222", "oai"):
            m, _ = build(store, read, "low")
            t = rf_time.measure(rf_time.bare(m, f"rf_{store}_{read}"))
            print(f"{store:<8}{read:<6}{len(m['cells']):>6}{C.area(m):>10.0f}{ports(m):>12.0f}{ports(m) / 1.2512 / 2 / 992:>16.2f}{t['read']:>16.2f}")
