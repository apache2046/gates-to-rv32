"""前缀树的模型：每一层谁和谁合并。正文里的图、部件和下面这张表都由它而来。

    python3 trees.py            16 位和 64 位：层数、节点数、扇出、连线，并和 Yosys 数出来的网表核对
    python3 trees.py show 16    把一棵树逐层打印出来

一棵树写成一个列表，每层一个字典 {i: j}：第 i 位手里的那一段，和以第 j 位开头的那一段合并。
"""
import re
import subprocess
import sys


def tree(kind, n):
    lv = (n - 1).bit_length()                       # log2(n)，向上取整
    if kind == "serial":                            # 一个接一个：就是行波进位
        return [{i: i - 1} for i in range(1, n)]
    if kind == "sklansky":                          # 左半块的每一位，都去合并右半块最左边那一位
        return [{i: (i >> k << k) - 1 for i in range(n) if i >> k & 1} for k in range(lv)]
    if kind == "koggestone":                        # 每一位都和右边 2^k 位处合并
        return [{i: i - 2 ** k for i in range(2 ** k, n)} for k in range(lv)]
    if kind == "brentkung":                         # 先收：跨度 1、2、4 …；再补：… 4、2、1
        up = [{i: i - d for i in range(2 * d - 1, n, 2 * d)} for d in (2 ** k for k in range(lv))]
        down = [{i: i - d for i in range(3 * d - 1, n, 2 * d)} for d in (2 ** k for k in range(lv - 2, -1, -1))]
        if len(up) > 1:                             # 收的最后一层和补的第一层互不相干，并成一层
            up[-1] = {**down.pop(0), **up[-1]}
        return up + down
    raise ValueError(kind)


def check(levels, n):
    """按定义核对：最后每一位都必须管到第 0 位，而且每次合并的两段恰好相邻。"""
    low = list(range(n))                            # low[i]：第 i 位手里的那一段，最低到哪一位
    for lev in levels:
        new = low[:]
        for i, j in lev.items():
            assert low[i] == j + 1, f"第 {i} 位的段到 {low[i]} 为止，和第 {j} 位接不上"
            new[i] = low[j]
        low = new
    assert low == [0] * n, low
    return True


def stats(levels, n):
    """层数、节点数、一个输出在同一层里最多送给几个节点、每层最多并排几根横线。"""
    fan = tracks = 0
    for lev in levels:
        for x in range(n):                          # 第 x 位的输出：自己这一位用一次，再加上来找它的那些
            fan = max(fan, (x in lev) + sum(j == x for j in lev.values()))
            tracks = max(tracks, len({j for i, j in lev.items() if j <= x < i}))
    return {"levels": len(levels), "nodes": sum(map(len, levels)), "fanout": fan, "tracks": tracks}


KINDS = {"serial": ("行波", "fulladd.sv ripple.sv", "ripple"), "sklansky": ("Sklansky", "sklansky.sv", "sklansky"),
         "koggestone": ("Kogge-Stone", "koggestone.sv", "koggestone"), "brentkung": ("Brent-Kung", "sol/brentkung.sv", "brentkung")}


def netlist_nodes(kind, n):
    """每个合并节点恰好有一个“或”，再加上把 cin 并进第 0 位的那一个。"""
    _, src, top = KINDS[kind]
    cmd = f"read_verilog -sv {src}; chparam -set N {n} {top}; hierarchy -top {top}; proc; flatten; opt_expr; opt_clean; techmap; opt_expr; opt_clean -purge; stat"
    out = subprocess.run(["yosys", "-p", cmd], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True).stdout
    return int(re.findall(r"^\s*(\d+)\s+\$_OR_$", out, re.M)[-1]) - 1


def main(argv):
    if argv[:1] == ["show"]:
        n = int(argv[1]) if len(argv) > 1 else 16
        for kind in list(KINDS)[1:]:
            print(KINDS[kind][0])
            for k, lev in enumerate(tree(kind, n)):
                print(f"  第 {k + 1} 层：" + "  ".join(f"{i}←{j}" for i, j in sorted(lev.items(), reverse=True)))
        return 0
    bad = 0
    for n in (16, 64):
        for kind, (name, _, _) in KINDS.items():
            t = tree(kind, n)
            check(t, n)
            s, real = stats(t, n), netlist_nodes(kind, n)
            ok = real == s["nodes"]
            bad += not ok
            print(f"  {n} 位  {name:<12} 层 {s['levels']:>3}   节点 {s['nodes']:>4}   扇出 {s['fanout']:>3}   横线 {s['tracks']:>3}   "
                  f"网表里数出 {real:>4} 个节点{'' if ok else '  和模型对不上'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
