"""证明两份译码器等价，或者找出一条让它们不同的指令（make eq-decoder 调用，在 cpu/single 里运行）。

用法：python3 alt/eq.py ../common/decoder.sv alt/decoder_eq.sv
做法：把两份译码器接到同样的输入上（alt/eq_decoder.sv），让 Yosys 自带的求解器去找一个能使 diff 为 1 的输入。
找不到，就说明对全部 2^32 种输入，要紧的输出都相同。
"""
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools"))
import rvsim  # noqa: E402
from env import tool_env  # noqa: E402

# ctrl_t 的成员，从最高位往下，以及各自的宽度（和 rv_pkg.sv 一致）
FIELDS = [("reg_we", 1), ("uses_rs1", 1), ("uses_rs2", 1), ("a_sel", 2), ("b_sel", 1), ("alu_op", 4), ("wb_sel", 2), ("mem_re", 1),
          ("mem_we", 1), ("branch", 1), ("jump", 1), ("jalr", 1), ("halt", 1), ("illegal", 1)]


def unpack(value: int) -> dict[str, int]:
    out, at = {}, sum(w for _, w in FIELDS)
    for name, w in FIELDS:
        at -= w
        out[name] = value >> at & (1 << w) - 1
    return out


def main() -> int:
    one, two = sys.argv[1:3]
    Path("build").mkdir(exist_ok=True)
    script = (f"read_verilog -sv ../common/alu_pkg.sv ../common/rv_pkg.sv {one}; rename decoder decoder_a; "
              f"read_verilog -sv {two}; rename decoder decoder_b; read_verilog -sv alt/eq_decoder.sv; prep -flatten -top eq_decoder; "
              "sat -verify -prove diff 0 -show insn -show a -show b -show imm_a -show imm_b")
    p = subprocess.run(["yosys", "-p", script], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=tool_env())
    Path("build/eq_decoder.log").write_text(p.stdout, encoding="utf-8")
    if p.returncode == 0 and "SAT proof finished - no model found: SUCCESS!" in p.stdout:
        print(f"PASS  {two} 和正确的译码器等价：对全部 2^32 种输入，要紧的输出都相同")
        return 0
    if "model found: FAIL" not in p.stdout:
        print("FAIL  没有得出结论：\n" + p.stdout[-1500:])
        return 1
    v = {m.group(1): int(m.group(2), 2) for m in re.finditer(r"^\s*\\(insn|a|b|imm_a|imm_b)\s.*?([01]+)\s*$", p.stdout, re.M)}
    print(f"FAIL  {two} 和正确的译码器不等价，例如这一条指令：{v['insn']:08x}  {rvsim.disasm(v['insn'])}")
    a, b = unpack(v["a"]), unpack(v["b"])
    for name, _ in FIELDS:
        if a[name] != b[name]:
            print(f"      {name}：应当是 {a[name]}，却是 {b[name]}")
    if v["imm_a"] != v["imm_b"]:
        print(f"      立即数：应当是 {v['imm_a']:08x}，却是 {v['imm_b']:08x}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
