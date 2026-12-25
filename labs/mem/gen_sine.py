"""生成一个周期的正弦表：256 个 8 位数，以十六进制写进 ex/sine.hex。用法：python3 gen_sine.py"""
import math
from pathlib import Path

N = 256
rows = [f"{int(127.5 + 127.5 * math.sin(2 * math.pi * k / N) + 0.5):02x}" for k in range(N)]
text = "// 正弦表：第 k 个数 = 127.5 + 127.5 * sin(2 * pi * k / 256)，四舍五入\n"
text += "\n".join(" ".join(rows[i:i + 16]) for i in range(0, N, 16)) + "\n"
Path(__file__).with_name("ex").joinpath("sine.hex").write_text(text, encoding="utf-8")
print(f"已写 ex/sine.hex：{N} 个数，最小 {min(rows)}，最大 {max(rows)}")
