"""CRC-32（以太网、zip 用的那一种，低位先行）：一次算 W 位，下一个状态是现在的状态和数据的一堆异或。

    python3 crc.py matrix 32      看一看这一堆异或长什么样
    python3 crc.py rtl            写出 rtl/ 里的几份：循环写法、按位列式子的写法、共享过的写法、换过基的写法
    python3 crc.py variants       打磨的每一个起点，也各写一份 RTL 交给工具（二十来分钟）
    python3 crc.py count          rtl/ 里共享过的几份各有几个异或，和逐位写、贪心比；顺便和矩阵核对
    python3 crc.py basis          换基：环里还剩几个异或；矩阵等式成立才算对
    python3 crc.py checkers       十一种检查器各综合几百次，比同样周期下的面积（几分钟）
    python3 crc.py sim            十一种检查器用同一个测试台仿真
    python3 crc.py rows 24 864cfb 8 [share]    任何一种高位先走的 CRC：每个输出位要异或哪几个；share 再找一找怎样共享

把 32 位的状态看成 GF(2) 上的列向量，处理一位数据就是乘一个 32 × 32 的 0/1 矩阵 A。一次 W 位就是乘 A^W：
每一行里有几个 1，就要把几个输入异或起来。
"""
from __future__ import annotations

import random
import re
import subprocess
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
import cellnet as C  # noqa: E402

POLY = 0xEDB88320
WORK = C.ROOT / "asic/hand/build/structure"


# ───────────────────────── GF(2) 上的矩阵：一个矩阵是 32 列，每列一个 32 位的数 ─────────────────────────
def serial(c: int, n: int = 1) -> int:
    for _ in range(n):
        c = c >> 1 ^ (POLY if c & 1 else 0)
    return c


def times(m: list[int], v: int) -> int:
    r, k = 0, 0
    while v:
        if v & 1:
            r ^= m[k]
        v, k = v >> 1, k + 1
    return r


def mul(a: list[int], b: list[int]) -> list[int]:
    return [times(a, c) for c in b]


def inverse(m: list[int]) -> list[int] | None:
    n, a, b = len(m), list(m), [1 << i for i in range(len(m))]
    for i in range(n):                                   # 对列做消元
        p = next((k for k in range(i, n) if a[k] >> i & 1), None)
        if p is None:
            return None
        a[i], a[p], b[i], b[p] = a[p], a[i], b[p], b[i]
        for k in range(n):
            if k != i and a[k] >> i & 1:
                a[k] ^= a[i]
                b[k] ^= b[i]
    return b


def rows(m: list[int], n: int = 32) -> list[int]:
    return [sum((c >> i & 1) << k for k, c in enumerate(m)) for i in range(n)]


def power(w: int) -> list[int]:
    """A^w 的 32 列。"""
    return [serial(1 << k, w) for k in range(32)]


ones = lambda m: sum(bin(c).count("1") for c in m)


# ───────────────────────── 共享异或：xorshare.cpp ─────────────────────────
def share(want: list[int], nin: int, cap: int = 0, seconds: float = 20, seed: int = 1) -> tuple[list[tuple[int, int, int]], str]:
    """want：每个式子一个掩码。返回一串 (结果, 左, 右) 和一行说明。答案存起来，同样的问题不再算。"""
    import hashlib
    src = HERE / "xorshare.cpp"
    exe = WORK / "xorshare"
    WORK.mkdir(parents=True, exist_ok=True)
    if not exe.exists() or exe.stat().st_mtime < src.stat().st_mtime:
        subprocess.run(["c++", "-O3", "-march=native", "-std=c++17", "-o", str(exe), str(src)], check=True)
    args = [str(nin), str(cap), str(seconds), str(seed), *[f"{w:x}" for w in want]]
    f = WORK / ("share_" + hashlib.sha256((" ".join(args) + src.read_text(encoding="utf-8")).encode()).hexdigest()[:16] + ".txt")
    if not f.exists():
        r = subprocess.run([str(exe), *args], capture_output=True, text=True, check=True)
        f.write_text(r.stdout, encoding="utf-8")
    head, *body = f.read_text(encoding="utf-8").strip().split("\n")
    return [tuple(int(x, 16) for x in b.split()) for b in body], head


# ───────────────────────── RTL ─────────────────────────
def loop_rtl(w: int, top: str = "crc32") -> str:
    return f"""// CRC-32，一次 {w} 位：最常见的写法，一位一位地推，循环 {w} 遍
module {top} (
    input  logic [31:0] crc,
    input  logic [{w - 1}:0] data,
    output logic [31:0] next
);
    always_comb begin
        next = crc;
        for (int i = 0; i < {w}; i++)
            next = {{1'b0, next[31:1]}} ^ ((next[0] ^ data[i]) ? 32'hEDB8_8320 : 32'h0);
    end
endmodule
"""


def mask_rtl(w: int, top: str = "crc32") -> str:
    """状态和数据先异或成 x，再每一位列一个式子。w 不到 32 位时，高位的状态直接移下来。"""
    low = [serial(1 << k, w) for k in range(w)]
    o = [f"// CRC-32，一次 {w} 位：每一位列成一个式子，掩码里的 1 说明用到 x 的哪几位。由 crc.py 生成", f"module {top} (", "    input  logic [31:0] crc,", f"    input  logic [{w - 1}:0] data,",
         "    output logic [31:0] next", ");", f"    logic [{w - 1}:0] x;", f"    assign x = crc[{w - 1}:0] ^ data;"]
    for i, r in enumerate(rows(low)):
        o.append(f"    assign next[{i}] = ^(x & {w}'h{r:0{(w + 3) // 4}x})" + (f" ^ crc[{i + w}]" if i + w < 32 else "") + ";")
    return "\n".join(o + ["endmodule"]) + "\n"


def net_rtl(gates, want, nin: int, name) -> tuple[list[str], list[str]]:
    """共享过的异或写成 RTL：返回（中间线的名字和赋值，每个式子用的那根线）。name(k)：第 k 个输入叫什么。"""
    at, o = {1 << k: name(k) for k in range(nin)}, []
    for i, (v, a, b) in enumerate(gates):
        at[v] = f"s{i}"
        o.append(f"    wire s{i} = {at[a]} ^ {at[b]};")
    return o, [at.get(w, "1'b0") for w in want]


def shared_rtl(w: int, cap: int = 0, seconds: float = 30, seed: int = 1, top: str = "crc32") -> str:
    want = rows([serial(1 << k, w) for k in range(w)])
    gates, head = share(want, w, cap, seconds, seed)
    o, line = net_rtl(gates, want, w, lambda k: f"x[{k}]")
    more = "" if not cap else f"，最多 {cap} 级"
    return "\n".join([f"// CRC-32，一次 {w} 位：异或共享到只剩 {len(gates)} 个{more}（另加 {w} 个把数据并进来）。由 crc.py 生成", f"module {top} (", "    input  logic [31:0] crc,", f"    input  logic [{w - 1}:0] data,",
                      "    output logic [31:0] next", ");", f"    wire [{w - 1}:0] x = crc[{w - 1}:0] ^ data;", *o]
                     + [f"    assign next[{i}] = {line[i]}" + (f" ^ crc[{i + w}]" if i + w < 32 else "") + ";" for i in range(32)] + ["endmodule"]) + "\n"


# ───────────────────────── 换一组基 ─────────────────────────
def basis(shift: int, w: int = 32) -> tuple[list[int], list[int], list[int]]:
    """新的状态 z 和原来的状态 c 的关系是 c = T z。T 的各列取 b、Mb、M²b……（M = A^w），于是 z 每次只是移一位，
    加上最高位反馈到固定的几处：和一次一位的移位寄存器一样简单。b 取哪个向量都行，这里取 A^shift 的第 0 列。
    返回 T 的列、T 的逆、反馈的那一列。"""
    M = power(w)
    c = serial(1 << 31, shift) if shift >= 0 else times(_back(-shift), 1 << 31)
    T = []
    for _ in range(32):
        T.append(c)
        c = times(M, c)
    I = inverse(T)
    return T, I, times(I, c)                             # c 这时是 M^32 b


def _back(n: int) -> list[int]:
    inv, r = inverse(power(1)), [1 << k for k in range(32)]
    for _ in range(n):
        r = mul(inv, r)
    return r


def check_basis(T, I, tap, w: int = 32) -> bool:
    """T 乘“移位加反馈”等于 M 乘 T，这就是证明：两种走法永远对得上。"""
    M = power(w)
    step = [1 << (k + 1) for k in range(31)] + [tap]
    return mul(T, step) == mul(M, T) and mul(T, I) == [1 << k for k in range(32)]


RESIDUE = zlib.crc32(b"\x00\x00\x00\x00" + zlib.crc32(b"\x00\x00\x00\x00").to_bytes(4, "little")) ^ 0xFFFFFFFF      # 一包数据连同它自己的 CRC 送进去，状态总是停在这个数
PORTS = """    input  logic        clk,
    input  logic        rst,          // 1：这个字是新的一包的开头
    input  logic [31:0] data,         // 每个周期一个字
    output logic        ok            // 到这里为止的数据，末尾 4 个字节正好是前面的 CRC
"""


def par(mask: int, name: str) -> str:
    return f"^({name} & 32'h{mask:08x})"


def one_check(gates: str = "") -> str:
    """原来的状态，常见的写法：数据先存一级，再和状态并成 x，c' = M x，矩阵只要一份。gates 是共享过的那份 RTL（rtl/crc32_s32_…），不写就一位列一个式子。"""
    M = rows(power(32))
    body, out = [], [par(M[i], "x") for i in range(32)]
    if gates:
        text = (HERE / f"rtl/{gates}.sv").read_text(encoding="utf-8")
        body, out = re.findall(r"^    wire s\d+ = .*;", text, re.M), [v for _, v in sorted((int(i), v) for i, v in re.findall(r"assign next\[(\d+)\] = (\S+);", text))]
    o = [f"// CRC-32 检查器，每个周期 32 位。原来的状态：c' = M (c ^ d){'，异或共享过' if gates else ''}。由 crc.py 生成", "module crc_check (", PORTS + ");", "    logic [31:0] c, d;", "    logic        first;",
         "    wire [31:0] x = (first ? 32'hffffffff : c) ^ d;", *body, "    always_ff @(posedge clk) begin", "        first <= rst;", "        d     <= data;", f"        ok    <= c == 32'h{RESIDUE:08x};"]
    return "\n".join(o + [f"        c[{i}] <= {v};" for i, v in enumerate(out)] + ["    end", "endmodule"]) + "\n"


def two_check(gates: str = "") -> str:
    """原来的状态，把数据那一半提前一个周期乘好：c' = M c ^ (M d)，矩阵要两份，换来环里少一个异或。"""
    M = rows(power(32))
    ones_in = times(power(32), 0xFFFFFFFF)               # 一包的开头，状态当成全 1
    body, W, L = [], [par(M[i], "data") for i in range(32)], [par(M[i], "c") for i in range(32)]
    if gates:
        text = (HERE / f"rtl/{gates}.sv").read_text(encoding="utf-8")
        g, out = re.findall(r"^    wire s\d+ = .*;", text, re.M), [v for _, v in sorted((int(i), v) for i, v in re.findall(r"assign next\[(\d+)\] = (\S+);", text))]
        turn = lambda x, bus, s: re.sub(r"\bs(\d+)", s + r"\1", re.sub(r"\bx\[", bus + "[", x))         # noqa: E731
        body, W, L = [turn(x, "data", "p") for x in g] + [turn(x, "c", "s") for x in g], [turn(x, "data", "p") for x in out], [turn(x, "c", "s") for x in out]
    o = [f"// CRC-32 检查器，每个周期 32 位。原来的状态：c' = M c ^ (M d)，M d 提前一个周期算好{'，异或共享过' if gates else ''}。由 crc.py 生成", "module crc_check (", PORTS + ");", "    logic [31:0] c, w;", "    logic        first;",
         *body, "    always_ff @(posedge clk) begin", "        first <= rst;", f"        ok    <= c == 32'h{RESIDUE:08x};"]
    o += [f"        w[{i}] <= {W[i]};" for i in range(32)] + [f"        c[{i}] <= (first ? 1'b{ones_in >> i & 1} : {L[i]}) ^ w[{i}];" for i in range(32)]
    return "\n".join(o + ["    end", "endmodule"]) + "\n"


def basis_check(cut: int, seconds: float = 60) -> str:
    """换过基的：环里只有一次移位、14 处反馈，再并上数据。cut 说数据那一半切在哪里：
    −1  数据存一级，乘完直接并进 z（和原来一样慢一拍出结果）
     0  乘完再存一级        1、2、3  还在第几级异或后面多存一级"""
    T, I, tap = basis(0)
    if not check_basis(T, I, tap):
        raise ValueError("矩阵等式不成立")
    W = rows(mul(I, power(32)))
    gates, _ = share(W, 32, 5, seconds)
    lev = {1 << k: 0 for k in range(32)}
    for v, a, b in gates:
        lev[v] = max(lev[a], lev[b]) + 1
    at = max(cut, 0)
    need = {x for v, a, b in gates if lev[v] > at for x in (a, b) if lev[x] <= at} | {w for w in W if lev[w] <= at}
    name = {1 << k: f"data[{k}]" for k in range(32)}
    late = cut >= 0
    o = ["// CRC-32 检查器，每个周期 32 位。状态换了一组基：c = T z，于是 z 每次移一位，最高位反馈到 14 处，和一次一位的写法一模一样。由 crc.py 生成", "module crc_check (", PORTS + ");",
         "    logic [31:0] z, w;", "    logic        first" + (", first_q;" if late else ";")]
    regs = sorted(need)
    o.append(f"    logic [{len(regs) - 1}:0] p;                         // 数据那一半，中间存一级")
    ff = ["    always_ff @(posedge clk) begin", "        first   <= rst;"] + (["        first_q <= first;"] if late else [])
    k = 0
    for part in (0, 1):
        for v, a, b in gates:
            if (lev[v] > at) != bool(part):
                continue
            o.append(f"    wire s{k} = {name[a]} ^ {name[b]};")
            name[v] = f"s{k}"
            k += 1
        if not part:
            for i, v in enumerate(regs):
                ff.append(f"        p[{i}] <= {name[v]};")
                name[v] = f"p[{i}]"
    if late:
        ff += [f"        w[{i}] <= {name[W[i]]};" for i in range(32)]
    else:
        o += [f"    assign w[{i}] = {name[W[i]]};" for i in range(32)]
    z0 = times(I, times(power(32), 0xFFFFFFFF))
    for i in range(32):
        step = (f"z[{i - 1}]" if i else "") + (" ^ " if i and tap >> i & 1 else "") + ("z[31]" if tap >> i & 1 else "")
        ff.append(f"        z[{i}] <= ({'first_q' if late else 'first'} ? 1'b{z0 >> i & 1} : {step}) ^ w[{i}];")
    ff += [f"        ok <= z == 32'h{times(I, RESIDUE):08x};", "    end", "endmodule"]
    return "\n".join(o + ff) + "\n"


# 检查器的各种写法。old 是原来的状态，new 换过基：文件名后半截: (怎样写, 测试台要不要 -DPLAIN：结论早一个周期出来)
CHECKERS = {"old_one": (lambda: one_check(), True), "old_one_c5": (lambda: one_check("crc32_s32_c5_1"), True), "old_one_c6": (lambda: one_check("crc32_s32_c6_2"), True), "old_one_c0": (lambda: one_check("crc32_s32_c0_2"), True),
            "old_two": (lambda: two_check(), True), "old_two_c5": (lambda: two_check("crc32_s32_c5_1"), True),
            "new_p0": (lambda: basis_check(-1), True), "new_p1": (lambda: basis_check(0), False), "new_p2_1": (lambda: basis_check(1), False), "new_p2_2": (lambda: basis_check(2), False), "new_p2_3": (lambda: basis_check(3), False)}


def sim() -> int:
    from env import tool_env
    WORK.mkdir(parents=True, exist_ok=True)
    for k, (_, early) in CHECKERS.items():
        exe = WORK / f"check_{k}.vvp"
        subprocess.run(["iverilog", "-g2012", "-Wall", "-Wno-timescale", *(["-DPLAIN"] if early else []), "-o", str(exe), f"rtl/crc_check_{k}.sv", "tb/tb_crc_check.sv"], cwd=HERE, env=tool_env(), check=True)
        r = subprocess.run(["vvp", "-n", str(exe)], env=tool_env(), stdin=subprocess.DEVNULL, capture_output=True, text=True)
        print(f"{k:<12}{r.stdout.strip()}")
        if r.returncode or "PASS" not in r.stdout:
            print(f"FAIL  {k}")
            return 1
    return 0


def checkers() -> int:
    """同样的周期，两边各取最小的一份。两边都有好几种写法，每一种都综合几百次。"""
    import toolside
    rs = {k: toolside.sweep(f"crc_check_{k}", f"asic/hand/structure/rtl/crc_check_{k}.sv", "crc_check") for k in CHECKERS}
    for who, say in (("old", "原来的状态"), ("new", "换过基的状态")):
        k = {n: r for n, r in rs.items() if n.startswith(who)}
        fast = min((r for v in k.values() for r in v), key=lambda r: r["delay"])
        print(f"{say}：{len(k)} 种写法，{sum(v[0]['runs'] for v in k.values())} 次综合，最短周期 {fast['delay']:.0f} ps")
    print("面积 µm²（— 做不到）；括号里是哪种写法，rtl/crc_check_….sv")
    print("  周期不超过     原来的状态              换过基的状态")
    for t in (1050, 1200, 1400, 1550, 1700, 2000, 2500, 100000):
        cell = []
        for who in ("old", "new"):
            fit = [(r["area"], n) for n, v in rs.items() if n.startswith(who) for r in v if r["delay"] <= t]
            cell.append(f"{min(fit)[0]:>5.0f}  ({min(fit)[1]})" if fit else "    —")
        print(f"  {'∞' if t == 100000 else t:>8}     {cell[0]:<22}  {cell[1]}".rstrip())
    return 0


XOR_ONLY = {"xor2", "xnor2", "xor3", "xnor3", "inv", "buf"}


def linear_proof(m: dict, func, ports=("crc", "data")) -> tuple[bool, str]:
    """只由异或、同或和反相器组成的电路，一定是“常数，加上几个输入的异或”。
    这样的函数，全 0 和每个输入单独为 1 时都对，就处处都对。"""
    import judge as J
    odd = {C.INFO[c["type"]]["base"] for c in m["cells"].values()} - XOR_ONLY
    if odd:
        return False, "里面有不是异或的单元：" + "、".join(sorted(odd))
    width = [len(m["ports"][p]["bits"]) for p in ports]
    n = sum(width)
    lanes = [0] + [1 << k for k in range(n)]
    ins, at = {}, 0
    for p, w in zip(ports, width):
        ins[p] = [sum(1 << j for j, v in enumerate(lanes) if v >> (at + i) & 1) for i in range(w)]
        at += w
    out = J.value(m, ins, (1 << len(lanes)) - 1)["next"]
    for j, v in enumerate(lanes):
        a = [v >> sum(width[:i]) & ((1 << w) - 1) for i, w in enumerate(width)]
        got = sum((b >> j & 1) << i for i, b in enumerate(out))
        if got != func(*a):
            at = "、".join(f"{p} = {x:#x}" for p, x in zip(ports, a))
            return False, f"{at}：应当是 {func(*a):#x}，网表算出 {got:#x}"
    return True, f"只有异或类的单元，{len(lanes)} 组输入全对，所以 2 的 {n} 次方种输入全对"


VARIANTS = {(8, 30): (0, 3, 4), (32, 200): (0, 5, 6)}          # 打磨从哪几份共享出发：（几位，找几秒）：最多几级，0 是不限；每一种两个种子


def shared_net(w: int, cap: int = 0, seed: int = 1, top: str = "crc32") -> dict:
    """把 rtl/ 里共享过的一份读回来，一个异或一个 xor2_1：打磨的起点。"""
    text = (HERE / f"rtl/crc32_s{w}_c{cap}_{seed}.sv").read_text(encoding="utf-8")
    n = C.Net(top, crc=("input", 32), data=("input", w), next=("output", 32))
    line = {f"x[{k}]": n.xor2_1(n.crc[k], n.data[k]) for k in range(w)} | {f"crc[{k}]": n.crc[k] for k in range(32)}
    for y, a, b in re.findall(r"wire (s\d+) = (\S+) \^ (\S+);", text):
        line[y] = n.xor2_1(line[a], line[b])
    for i, a, b in re.findall(r"assign next\[(\d+)\] = (\S+?)(?: \^ (\S+))?;", text):
        n.next[int(i)] = n.xor2_1(line[a], line[b]) if b else line[a]
    return n.module()


def greedy(want: list[int], tries: int = 40) -> int:
    """最常见的共享办法：每次挑同时出现在最多式子里的一对，合成一根新线。几对一样多时随便挑，试很多遍取最好。返回一共几个异或。"""
    return min(_greedy(want, random.Random(k)) for k in range(tries))


def _greedy(want: list[int], r: random.Random) -> int:
    left, n = [[1 << i for i in range(64) if v >> i & 1] for v in want], 0
    while any(len(a) > 1 for a in left):
        seen: dict[tuple, int] = {}
        for a in left:
            for i, p in enumerate(sorted(a)):
                for q in sorted(a)[i + 1:]:
                    seen[p, q] = seen.get((p, q), 0) + 1
        most = max(seen.values())
        p, q = r.choice([k for k, v in seen.items() if v == most])
        n += 1
        left = [[x for x in a if x not in (p, q)] + [p ^ q] if p in a and q in a else a for a in left]
    return n


def read_shared(name: str, w: int) -> tuple[int, int]:
    """把 rtl/ 里共享过的那份读回来，一根线一根线地算出它由哪几个输入异或成，和矩阵核对。返回（几个异或，最深几级）。"""
    text = (HERE / "rtl" / name).read_text(encoding="utf-8")
    at = {f"x[{k}]": (1 << k, 0) for k in range(w)}
    for y, a, b in re.findall(r"wire (s\d+) = (\S+) \^ (\S+);", text):
        at[y] = (at[a][0] ^ at[b][0], max(at[a][1], at[b][1]) + 1)
    want = rows([serial(1 << k, w) for k in range(w)])
    for i, a in re.findall(r"assign next\[(\d+)\] = ([^; ]+)", text):
        if (at[a][0] if a in at else 0) != want[int(i)]:
            raise ValueError(f"{name} 的 next[{i}] 和矩阵对不上")
    return text.count("wire s"), max(d for _, d in at.values())


def any_rows(n: int, poly: int, w: int) -> list[int]:
    """任何一种高位先走的 CRC：n 位状态，一次 w 位。返回每个输出位要异或哪几位 s（s 是状态的高 w 位异或上数据）。"""
    cols = []
    for k in range(w):
        s = 1 << (n - w + k)
        for _ in range(w):
            s = (s << 1 ^ (poly if s >> (n - 1) & 1 else 0)) & (1 << n) - 1
        cols.append(s)
    return [sum((cols[k] >> i & 1) << k for k in range(w)) for i in range(n)]


def program(want: list[int], w: int, seconds: float = 10) -> list[str]:
    """把共享的结果写成一行一个异或：t0 = s1 ^ s4 …，最后是每个输出位等于哪一个。"""
    gates, _ = share([x for x in want if x], w, 0, seconds)
    name = {1 << k: f"s[{k}]" for k in range(w)}
    out = []
    for i, (v, a, b) in enumerate(gates):
        name[v] = f"t{i}"
        out.append(f"t{i} = {name[a]} ^ {name[b]}")
    return out + ["输出：" + "，".join(f"[{i}] {name[x]}" for i, x in enumerate(want) if x)]


def check_next(func, w: int, n: int = 2000) -> bool:
    """func(crc, data) 和 Python 自带的 zlib 比。"""
    import random
    r = random.Random(3)
    for _ in range(n):
        c, d = r.getrandbits(32), r.getrandbits(w)
        if func(c, d) != zlib.crc32(d.to_bytes(w // 8, "little"), c ^ 0xFFFFFFFF) ^ 0xFFFFFFFF:
            return False
    return True


def main() -> int:
    if sys.argv[1:] == ["variants"]:
        for w, sec in VARIANTS:
            for cap in VARIANTS[w, sec]:
                for seed in (1, 2):
                    (HERE / f"rtl/crc32_s{w}_c{cap}_{seed}.sv").write_text(shared_rtl(w, cap, sec, seed), encoding="utf-8")
        return 0
    if sys.argv[1:] == ["count"]:
        for (w, _), caps in VARIANTS.items():
            want = rows([serial(1 << k, w) for k in range(w)])
            got = {c: min(read_shared(f"crc32_s{w}_c{c}_{s}.sv", w) for s in (1, 2)) for c in caps}
            print(f"一次 {w:>2} 位：一位一位地写 {sum(max(bin(v).count('1') - 1, 0) for v in want)} 个异或，贪心试 40 遍最好 {greedy(want)} 个，专门的搜索 {got[0][0]} 个")
            print("          限制级数时：" + "，".join(f"{c} 级 {got[c][0]} 个" for c in caps if c))
        print("PASS  12 份 RTL 的每个输出都和矩阵一致")
        return 0
    if sys.argv[1:] == ["basis"]:
        M = rows(power(32))
        T, inv, tap = basis(0)
        ones = lambda m: sum(bin(v).count("1") for v in m)
        if not check_basis(T, inv, tap):
            print("FAIL  矩阵等式不成立")
            return 1
        W = rows(mul(inv, power(32)))
        print(f"原来：环里每一位最多要异或 {max(bin(v).count('1') for v in M)} 个旧状态，一共 {ones(M)} 个 1")
        print(f"换基以后：环里是移一位，再把最高位并进 {bin(tap).count('1')} 处（{tap:#010x}），每一位最多异或 2 个")
        print(f"环外的数据那一半：{ones(W)} 个 1，原来是 {ones(M)} 个")
        print("PASS  T 乘新矩阵等于 M 乘 T，两边的 1024 个数都相等，所以两个环算的是同一件事")
        return 0
    if sys.argv[1:] == ["checkers"]:
        return checkers()
    if sys.argv[1:] == ["sim"]:
        return sim()
    if sys.argv[1:2] == ["rows"] and len(sys.argv) >= 5:
        n, poly, w = int(sys.argv[2]), int(sys.argv[3], 16), int(sys.argv[4])
        want = any_rows(n, poly, w)
        print(f"{n} 位 CRC，多项式 {poly:#x}，一次 {w} 位。s = 状态的高 {w} 位异或数据。每个输出位要异或哪几位 s：")
        for i, x in enumerate(want):
            print(f"  [{i:>2}] " + " ".join(f"s{k}" for k in range(w) if x >> k & 1))
        print(f"一位一位地写要 {sum(bin(x).count('1') - 1 for x in want)} 个异或")
        if "share" in sys.argv:
            print("共享以后：\n  " + "\n  ".join(program(want, w)))
        return 0
    a = sys.argv[1:]
    if a[:1] == ["matrix"]:
        w = int(a[1])
        for i, r in enumerate(rows([serial(1 << k, w) for k in range(w)])):
            print(f"  next[{i:2}] = " + " ".join("■" if r >> k & 1 else "·" for k in range(w)) + f"   {bin(r).count('1')}")
        return 0
    if a[:1] == ["rtl"]:
        assert check_next(lambda c, d: serial(c ^ d, 32), 32)
        for w in (8, 32):
            (HERE / f"rtl/crc32_loop{w}.sv").write_text(loop_rtl(w), encoding="utf-8")
            (HERE / f"rtl/crc32_mask{w}.sv").write_text(mask_rtl(w), encoding="utf-8")
        for k, (make, _) in CHECKERS.items():
            (HERE / f"rtl/crc_check_{k}.sv").write_text(make(), encoding="utf-8")
        return 0
    sys.exit(__doc__)


if __name__ == "__main__":
    sys.exit(main())
