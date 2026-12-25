#!/usr/bin/env python3
"""把 data/float.json 里的浮点权重换成 int8，写出程序 sw/apps/digits 要用的几个文件，再看看准确率掉了多少。

    python3 -B quantize.py              量化、比较准确率、写文件
    python3 -B quantize.py --bits       再试一试 6、5、4、3、2 位的权重
    python3 -B quantize.py --show       把第一层的几个数一步一步算给你看
    python3 -B quantize.py --json 0,2   测试集里的第 0、2 张图，和整数网络的回答（只用 data/ 里的文件）

一个实数 r 用一个 int8 的 q 表示：r = (q − 零点) × 刻度。
    像素      0 – 16 的整数，本来就是 q。刻度 1/16，零点 0，没有误差
    权重      刻度 = 绝对值最大的那个 ÷ 127，零点 0
    隐藏层    ReLU 之后没有负数，所以把 0 放在 −128：刻度 = 最大值 ÷ 255，零点 −128，256 个格子全用上。
              这样一来，低于 0 的夹到 −128，正好就是 ReLU，不用另外做
    偏置      int32，刻度 = 输入的刻度 × 权重的刻度，这样才能和 Σ w × x 直接相加
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from golden import matmul, quant  # noqa: E402
from train import forward, samples  # noqa: E402

DATA = Path(__file__).resolve().parent / "data"


def quantize_row(row: list[float], scale: float, top: int = 127) -> list[int]:
    return [max(-top, min(top, round(v / scale))) for v in row]


def fixed(r: float) -> tuple[int, int]:
    """把实数 r 写成 mult ÷ 2^shift，mult 是 16 位整数，而且尽量大：这样误差最小"""
    shift = 15 - math.floor(math.log2(r))
    mult = round(r * 2**shift)
    return (mult, shift) if mult < 65536 else (mult // 2, shift - 1)


def quantize(net: dict, h_max: float, top: int = 127) -> dict:
    """浮点网络 → 整数网络。top：权重的绝对值最多到几，127 就是 8 位"""
    sx, sh = 1 / 16, h_max / 255
    s1, s2 = (max(abs(v) for row in net[w] for v in row) / top for w in ("w1", "w2"))
    w1 = [quantize_row(r, s1, top) for r in net["w1"]]
    w2 = [quantize_row(r, s2, top) for r in net["w2"]]
    b1 = [round(b / (sx * s1)) for b in net["b1"]]
    # 隐藏层的零点是 −128，所以 Σ w × (q + 128) = Σ w × q + 128 × Σ w。后一项和输入无关，先算好，并进偏置
    b2 = [round(b / (sh * s2)) + 128 * sum(w) for b, w in zip(net["b2"], w2)]
    mult, shift = fixed(sx * s1 / sh)
    return {"w1": w1, "b1": b1, "w2": w2, "b2": b2, "mult": mult, "shift": shift, "zero": -128, "s1": s1, "s2": s2, "sh": sh}


def infer(q: dict, x: list[int]) -> tuple[list[int], list[int]]:
    """和硬件一样，只用整数：(隐藏层的 32 个 int8, 10 个 int32 的分数)"""
    h = [quant(v, q["mult"], q["shift"], q["zero"]) for v in matmul(q["w1"], q["b1"], [x])[0]]
    return h, matmul(q["w2"], q["b2"], [h])[0]


def best(score: list) -> int:
    return score.index(max(score))


def rows_bytes(w: list[list[int]], b: list[int]) -> bytes:
    """加速器要的格式：一行一行，每行先是 int32 的偏置，再是 int8 的权重"""
    return b"".join(bias.to_bytes(4, "little", signed=True) + bytes(v & 255 for v in row) for row, bias in zip(w, b))


def show(net: dict, q: dict, x: list[int]) -> None:
    """第 0 个隐藏单元：一边用浮点数算，一边用整数算"""
    i = next(k for k, v in enumerate(forward(net, [p / 16 for p in x])[0]) if v > 1)
    real = net["b1"][i] + sum(w * p / 16 for w, p in zip(net["w1"][i], x))
    acc = matmul([q["w1"][i]], [q["b1"][i]], [x])[0][0]
    unit = q["s1"] / 16
    print(f"第 {i} 个隐藏单元，输入是测试集的第 1 张图")
    print(f"  权重的刻度 {q['s1']:.6f}：例如 {net['w1'][i][11]:+.5f} → {q['w1'][i][11]:+d}（代表 {q['w1'][i][11] * q['s1']:+.5f}）")
    print(f"  和的刻度   {q['s1']:.6f} ÷ 16 = {unit:.8f}")
    print(f"  浮点的和   {real:.5f}")
    print(f"  整数的和   {acc}，代表 {acc * unit:.5f}")
    print(f"  隐藏层刻度 {q['sh']:.6f}，所以要乘 {unit:.8f} ÷ {q['sh']:.6f} = {unit / q['sh']:.8f} ≈ {q['mult']} ÷ 2^{q['shift']}")
    exact = acc * q["mult"] / 2 ** q["shift"]
    out = quant(acc, q["mult"], q["shift"], q["zero"])
    print(f"  {acc} × {q['mult']} ÷ 2^{q['shift']} = {exact:.3f}，四舍五入 {out + 128}，加零点 −128 → {out}")
    print(f"  {out} 代表 ({out} + 128) × {q['sh']:.6f} = {(out + 128) * q['sh']:.5f}，和 {real:.5f} 差 {abs((out + 128) * q['sh'] - real):.5f}")


def pictures(which: str) -> None:
    """只用随课的文件：100 张图和量化好的权重"""
    images, labels = (DATA / "images.bin").read_bytes(), (DATA / "labels.bin").read_bytes()
    con = dict(line.split()[1:3] for line in (DATA / "net.h").read_text(encoding="utf-8").splitlines() if line.startswith("#define"))
    s8 = lambda b: [v - 256 if v > 127 else v for v in b]                                    # noqa: E731
    q = {"mult": int(con["HIDDEN_MULT"]), "shift": int(con["HIDDEN_SHIFT"]), "zero": int(con["HIDDEN_ZERO"].strip("()"))}
    for name, width in (("1", 64), ("2", 32)):
        rows = (DATA / f"w{name}.bin").read_bytes()
        cut = [rows[i:i + 4 + width] for i in range(0, len(rows), 4 + width)]
        q["b" + name], q["w" + name] = [int.from_bytes(r[:4], "little", signed=True) for r in cut], [s8(r[4:]) for r in cut]
    out = []
    for i in map(int, which.split(",")):
        x = list(images[64 * i:64 * i + 64])
        out.append({"x": x, "label": labels[i], "says": best(infer(q, x)[1])})
    print(json.dumps(out))


def main() -> int:
    if "--json" in sys.argv:
        pictures(sys.argv[-1])
        return 0
    net = json.loads((DATA / "float.json").read_text())
    train, test = samples("optdigits.tra"), samples("optdigits.tes")
    hidden = sorted(v for x, _ in train for v in forward(net, [p / 16 for p in x])[0])
    h_max = hidden[int(len(hidden) * 0.9999)]                # 不取最大的那个：为了万分之一的极端值，让所有的格子都变粗，不划算
    q = quantize(net, h_max)
    if "--show" in sys.argv:
        show(net, q, test[0][0])
        return 0

    float_says = [best(forward(net, [p / 16 for p in x])[1]) for x, _ in test]
    int_says = [best(infer(q, x)[1]) for x, _ in test]
    labels = [y for _, y in test]
    print(f"隐藏层最大到 {hidden[-1]:.2f}，刻度按 {h_max:.2f} 定；舍入：× {q['mult']} ÷ 2^{q['shift']}，零点 {q['zero']}")
    for n, name in ((len(test), "测试集全部"), (100, "测试集前 100 张")):
        f, i = (sum(a == b for a, b in zip(says[:n], labels)) for says in (float_says, int_says))
        print(f"{name}：浮点 {f}/{n} = {f / n:.2%}，int8 {i}/{n} = {i / n:.2%}，两者答案不同的有 {sum(a != b for a, b in zip(float_says[:n], int_says))} 张")
    block = [sum(a == b for a, b in zip(int_says[i:i + 100], labels[i:i + 100])) for i in range(0, len(test) - 99, 100)]
    print(f"测试集每 100 张一段：最好的一段认对 {max(block)} 张，最差的一段 {min(block)} 张")
    if "--bits" in sys.argv:
        for bits in (8, 6, 5, 4, 3, 2):
            qb = quantize(net, h_max, 2 ** (bits - 1) - 1)
            good = sum(best(infer(qb, x)[1]) == y for x, y in test)
            print(f"权重 {bits} 位：{good / len(test):.2%}")
        return 0

    (DATA / "w1.bin").write_bytes(rows_bytes(q["w1"], q["b1"]))
    (DATA / "w2.bin").write_bytes(rows_bytes(q["w2"], q["b2"]))
    (DATA / "images.bin").write_bytes(b"".join(bytes(x) for x, _ in test[:100]))
    (DATA / "labels.bin").write_bytes(bytes(labels[:100]))
    (DATA / "net.h").write_text(f"""// 由 quantize.py 生成：隐藏层怎样从 int32 变回 int8
#define HIDDEN_MULT   {q['mult']}
#define HIDDEN_SHIFT  {q['shift']}
#define HIDDEN_ZERO   ({q['zero']})
""", encoding="utf-8")
    print("写进 data/：" + "、".join(f"{f} {(DATA / f).stat().st_size} 字节" for f in ("w1.bin", "w2.bin", "images.bin", "labels.bin")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
