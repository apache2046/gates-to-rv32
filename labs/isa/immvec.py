"""给 tb_immgen.sv 出题：随机挑立即数，让汇编器 rvasm 编码成指令，立即数本身就是标准答案。

用法：python3 immvec.py 输出文件。每行三个十六进制数：格式（0 I、1 S、2 B、3 U、4 J） 指令 立即数
"""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import rvasm  # noqa: E402

PC = 0x100000                       # 分支和 jal 写的是目标地址，从一个够大的地址跳才能往两边跳
rng = random.Random(5)


def values(lo: int, hi: int, step: int) -> list[int]:
    """两头、0 附近、每一位单独为 1，再加 60 个随机数。"""
    fixed = {lo, hi, 0, step, -step} | {1 << k for k in range(32)} | {-(1 << k) for k in range(32)}
    keep = sorted(v for v in fixed if lo <= v <= hi and v % step == 0)
    return keep + [rng.randrange(lo, hi + 1, step) for _ in range(60)]


def r() -> str:
    return f"x{rng.randrange(32)}"


rows = []
for v in values(-2048, 2047, 1):
    rows.append((0, rvasm.encode_one(f"addi {r()}, {r()}, {v}"), v))
    rows.append((1, rvasm.encode_one(f"sw {r()}, {v}({r()})"), v))
for v in values(-4096, 4094, 2):
    rows.append((2, rvasm.encode_one(f"bne {r()}, {r()}, {PC + v}", PC), v))
for v in values(0, 0xFFFFF, 1):
    rows.append((3, rvasm.encode_one(f"lui {r()}, {v}"), v << 12))
for v in values(-(1 << 20), (1 << 20) - 2, 2):
    rows.append((4, rvasm.encode_one(f"jal {r()}, {PC + v}", PC), v))
Path(sys.argv[1]).write_text("".join(f"{f:x} {insn:08x} {imm & 0xFFFFFFFF:08x}\n" for f, insn, imm in rows))
