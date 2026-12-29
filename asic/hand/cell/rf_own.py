"""用自己画的存储单元搭一个寄存器堆：32 个字、每个字 32 位、两个读口、一个写口。

    m, where = build()              网表；where[实例] = {"role", "b", "bank", …}，摆放程序靠它排坐标

和上一章、下一章的手工版同一个外壳（rf_hand）、同一个写法：clk 为低时写，周期末尾读口已经看得到新值（等于 BYPASS = 1）。

读口不再译 32 选 1：地址低三位译成 8 根选择线，四个 bank（每个 8 个字、两个单元）一起读，每个 bank 一根短位线，最后用地址高两位四选一。
四选一拆成三个反相的二选一：前两个各夹在两个 bank 中间，位线到那里就停；它们的输出有力气，再走到中央的第三个。
（第一版把一个 mux4_1 放在正中央，外侧两个 bank 的位线要横穿一个 bank，56 fF，升高一次 1.5 ns，整块慢了三成。mux="mid" 还能搭出那一版。）
这样每根位线上任何时候都恰好有一个字在驱动，不会悬空。x0 占着一位存储，但读它的时候在出口强制成 0。

park=True 时，没有被问到的三个 bank 停在自己的第 0 个字上，地址低三位怎样变都不跟着动：选择线、位线少翻一大半。
不能把它们的选择线全关掉，那样位线就没有人驱动了。反相器换成与非门，每个口多四个小译码，不用锁存器。

build(bit="lib") 是公平的对手：同一个结构，每一位换成库里最好的搭法，两个咬在一起的 a21oi_1 存，两个三态反相器 einvn_1 读。
"""
from __future__ import annotations

import own  # noqa: F401  先把自己的单元并进库里
import cellnet as C

B, CELL = 32, "hand__rf4r2_1"
SIZE = {"bn": "nand2_1", "bk": "inv_2", "park0": "nor2_2", "parkn": "nand2_2", "din": "dlygate4sd3_1", "ainv": "inv_2", "lo": "and3_2", "wlo": "and3_2", "sel": "inv_2", "seln": "inv_2", "mid": "nand3_1", "g": "and2_4", "grp": "nor2_2", "dn": "inv_4", "d": "inv_4", "s": "buf_8", "z": "nor2_2", "zb": "and2_2", "mux": "mux4_1", "m2": "mux2i_1"}


LIB_SIZE = {"seln": "inv_4", "g": "and2_4", "rd": "einvn_1", "d": "inv_8", "dn": "inv_8"}


class Own(C.Net):
    both, mid, park = True, False, False

    def __init__(self, size: dict):
        super().__init__("rf_hand", clk=("input", 1), we=("input", 1), waddr=("input", 5), wdata=("input", B), raddr1=("input", 5), rdata1=("output", B), raddr2=("input", 5), rdata2=("output", B))
        self.sz, self.where = {**SIZE, **size}, {}

    def put(self, short: str, role: str, *ins, out=None, **at):
        name = role + "".join(f"_{k}{v}" for k, v in at.items())
        self.where[name] = {"role": role, **at}
        return self.cell(self.sz.get(short, short), *ins, name=name, out=out)

    def pins(self, short: str, role: str, at: dict, out=None, **pins):
        name = role + "".join(f"_{k}{v}" for k, v in at.items())
        self.where[name] = {"role": role, **at}
        return self.cell(self.sz.get(short, short), name=name, out=out, **pins)

    def phases(self, bits, tag: str, **at) -> list[tuple]:
        out = []
        for i, a in enumerate(bits):
            n = self.put("ainv", f"{tag}n", a, k=i, **at)
            out.append((n, self.put("ainv", f"{tag}t", n, k=i, **at)))
        return out

    def write_side(self) -> tuple[list, list, list]:
        t = self.phases(self.waddr, "wa")
        lo = [self.put("wlo", "wlo", t[2][x >> 2], t[1][x >> 1 & 1], t[0][x & 1], x=x) for x in range(8)]
        g: list = []
        for h in range(4):
            n = self.put("mid", "whn", self.we[0], t[4][h >> 1], t[3][h & 1], h=h)
            grp = self.put("grp", "grp", self.clk[0], n, h=h)                 # 地址和使能稳住以后，只有时钟能让这一组的写脉冲动
            g += [self.put("g", "g", grp, lo[x], w=8 * h + x) if 8 * h + x else "0" for x in range(8)]
        # 时钟升起时，写脉冲要先关严，下一个周期的数据才许到。没有这 32 个延迟单元，ff 角新数据早到 23 ps，全靠单元自己负的保持时间兜着
        slow = [self.put("din", "din", x, b=b) for b, x in enumerate(self.wdata)] if self.sz["din"] else self.wdata
        dn = [self.put("dn", "dn", x, b=b) for b, x in enumerate(slow)]
        d = [self.put("d", "d", x, b=b) for b, x in enumerate(dn)]
        return g, d, dn

    def read_side(self, p: int, addr) -> tuple[list, list, list, int]:
        """→ (每个 bank 的 8 根选择线, 它们的反相, 四选一的两根选择线, x0 标志)"""
        t = self.phases(addr, "ra", p=p)
        lo = [self.put("lo", "rlo", t[2][x >> 2], t[1][x >> 1 & 1], t[0][x & 1], p=p, x=x) for x in range(8)]
        if self.park:
            off = [self.put("bn", "bn", t[4][h >> 1], t[3][h & 1], p=p, h=h) for h in range(4)]         # 0：问的正是这个 bank
            on = [self.put("bk", "bk", off[h], p=p, h=h) for h in range(4)]
            seln = [[self.put("park0", "seln", lo[0], off[h], p=p, h=h, x=0)] + [self.put("parkn", "seln", lo[x], on[h], p=p, h=h, x=x) for x in range(1, 8)] for h in range(4)]
        else:
            seln = [[self.put("seln", "seln", lo[x], p=p, h=h, x=x) for x in range(8)] for h in range(4)]
        sel = [[self.put("sel", "sel", seln[h][x], p=p, h=h, x=x) for x in range(8)] for h in range(4)] if self.both else None      # 库里的三态门自己带反相器，只要一根
        if self.mid:
            s = [self.put("s", "s", t[3 + i][1], p=p, i=i) for i in (0, 1)]
        else:                                                                               # 左右两处的二选一各用一只驱动，中央的一只
            s = [self.put("s", "s", t[3][1], p=p, i=0), self.put("s", "s", t[3][1], p=p, i=1), self.put("s", "s", t[4][1], p=p, i=2)]
        nz = self.pins("nand3_1", "nz0", {"p": p}, A=t[4][0], B=t[3][0], C=lo[0])           # x0：0，别的：1
        iz = self.put("inv_4", "iz", nz, p=p)
        return sel, seln, s, (iz, self.put("inv_4", "nz", iz, p=p))


def build(bit: str = "own", mux: str = "split", park: str = "", **size) -> tuple[dict, dict]:
    n = Own({**(LIB_SIZE if bit == "lib" else {}), **size})
    n.both, n.mid, n.park = bit == "own", mux == "mid", bool(park)
    g, d, dn = n.write_side()
    ports = [n.read_side(p, a) for p, a in enumerate((n.raddr1, n.raddr2))]
    for b in range(B):
        line = [[n.wire() for _ in range(4)] for _ in range(2)]
        for h in range(4):
            for c in range(2 if bit == "own" else 0):
                pins = {"D": d[b], "DN": dn[b]}
                for i in range(4):
                    x = 4 * c + i
                    pins |= {f"W{i}": g[8 * h + x], f"RA{i}": ports[0][0][h][x], f"RAN{i}": ports[0][1][h][x], f"RB{i}": ports[1][0][h][x], f"RBN{i}": ports[1][1][h][x]}
                n.pins(CELL, "m", {"b": b, "h": h, "c": c}, out=[line[0][h], line[1][h]], **pins)
            for x in range(8 if bit == "lib" else 0):
                w, at = 8 * h + x, {"w": 8 * h + x, "b": b}
                q, qn = (n.wire(), n.wire()) if w else ("0", "1")                                      # x0 没有存储，可是读它的时候位线也要有人驱动
                if w:
                    n.pins("a21oi_1", "n", at, out=qn, A1=d[b], A2=g[w], B1=q)
                    n.pins("a21oi_1", "q", at, out=q, A1=dn[b], A2=g[w], B1=qn)
                for p, r in enumerate(("ra1", "rb1")):                                                     # 两个读口都接在 n 上：写 0 的路 g → q → n → 读口，量时序的程序会专门算它
                    n.pins("rd", r, at, out=line[p][h], A=qn, TE_B=ports[p][1][h][x])
        for p, data in enumerate((n.rdata1, n.rdata2)):
            s, (iz, nz) = ports[p][2], ports[p][3]
            if n.mid:
                y = n.pins("mux", "mux", {"b": b, "p": p}, A0=line[p][0], A1=line[p][1], A2=line[p][2], A3=line[p][3], S0=s[0], S1=s[1])
            else:                                                                               # 反相两次，极性不变
                half = [n.pins("m2", "mx", {"b": b, "p": p, "s": k}, A0=line[p][2 * k], A1=line[p][2 * k + 1], S=s[k]) for k in (0, 1)]
                y = n.pins("m2", "mux", {"b": b, "p": p}, A0=half[0], A1=half[1], S=s[2])
            data[b] = n.put("z", "z", y, iz, b=b, p=p) if p == 0 and bit == "own" else n.put("zb", "z", y, nz, b=b, p=p)      # 自己的单元，A 口的位线是反相的，或非门正好反回来
    return n.module(), n.where


if __name__ == "__main__":
    import sys
    m, _ = build(*(["lib"] if "lib" in sys.argv else []))
    print(f"单元 {len(m['cells'])} 个，{C.area(m):.0f} µm²；" + "，".join(f"{k} × {v}" for k, v in C.count(m).items()))
    if "write" in sys.argv:
        print(C.write(m, own.HERE / "build" / "rf_own.v"))
