"""重新生成本目录里改坏的小处理器（python3 -B steps/bugs/make.py）。"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "tb"))
from mkbug import make  # noqa: E402

make(HERE, [
    ("../step2.sv", "zeroext", "assign imm = {{20{insn[31]}}, insn[31:20]};", "assign imm = {20'b0, insn[31:20]};"),
    ("../step2.sv", "bit30", "assign alt    = insn[30] && (is_reg || funct3 == 3'b101);", "assign alt    = insn[30];"),
    ("../step3.sv", "wholeword", ".we         (is_store && !rst),\n        .store_data (rs2_data),\n        .wstrb      (dmem_wstrb),",
     ".we         (is_store && !rst),\n        .store_data (rs2_data),\n        .wstrb      (),"),
    ("../step4.sv", "pcplus4", "assign alu_a  = is_branch ? pc : rs1_data;", "assign alu_a  = is_branch ? pc + 32'd4 : rs1_data;"),
    ("../step5.sv", "jalr", "take ? {alu_y[31:1], alu_y[0] && !is_jalr} : pc_plus4", "take ? alu_y : pc_plus4"),
])
# wholeword 还差一句：不管存几个字节，整个字都写
p = HERE / "step3__wholeword.sv"
t = p.read_text(encoding="utf-8")
p.write_text(t.replace("    assign dmem_addr = {alu_y[31:2], 2'b00};\n", "    assign dmem_addr = {alu_y[31:2], 2'b00};\n    assign dmem_wstrb = (is_store && !rst) ? 4'b1111 : 4'b0000;\n"), encoding="utf-8")
