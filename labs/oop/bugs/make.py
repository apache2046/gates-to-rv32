#!/usr/bin/env python3
"""生成本目录下“只改了一处”的有错的 FIFO：python3 -B bugs/make.py

每一份都由 ../fifo.sv 替换一段文字得到，fifo.sv 改动后重新运行即可保持同步。
三章（oop、uvm、cocotb）的 testbench 用的是同一批错误，这样才好比较。
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
GOOD = HERE.parent / "fifo.sv"

FULL = "assign full  = (wr_addr == rd_addr) && (wr_ptr[AW] != rd_ptr[AW]);"

# （文件名，编号，说明，原来的文字，改成的文字）。说明只写在这里，不写进生成的文件
BUGS = [
    ("lap", "A", "把“写指针多绕了一圈”想成了“写指针绕过了、读指针还没绕过”",
     FULL, "assign full  = (wr_addr == rd_addr) && wr_ptr[AW] && !rd_ptr[AW];"),
    ("full32", "B", "满的判断写成了 32 位的比较，读指针过半之后永远不成立",
     FULL, "assign full  = (wr_ptr == rd_ptr + DEPTH);"),
    ("push", "C", "满了还照样写",
     "assign push      = in_valid  && in_ready;     // 这个周期真的写进去了",
     "assign push      = in_valid;"),
    ("elseif", "D", "同一个周期又写又读时，读指针没有前进",
     "            if (pop)  rd_ptr <= rd_ptr + 1'b1;",
     "            else if (pop) rd_ptr <= rd_ptr + 1'b1;"),
    ("zero", "E", "以为存储器里本来就是 0，写 0 的时候省掉了写操作",
     "if (push) mem[wr_addr] <= in_data;",
     "if (push && in_data != '0) mem[wr_addr] <= in_data;"),
    ("timeout", "F", "队首的数据 12 个周期没人取，就当作没人要，扔掉了",
     "    assign pop       = out_valid && out_ready;    // 这个周期真的被取走了",
     "    logic [3:0] idle;\n"
     "    always_ff @(posedge clk)\n"
     "        if (rst || !out_valid || pop) idle <= '0;\n"
     "        else                          idle <= idle + 4'd1;\n"
     "    assign pop       = out_valid && (out_ready || idle == 4'd12);"),
]


def main() -> int:
    good = GOOD.read_text(encoding="utf-8")
    for name, no, note, old, new in BUGS:
        if good.count(old) != 1:
            print(f"fifo_{name}: 要替换的文字在 fifo.sv 里出现了 {good.count(old)} 次，应为 1 次")
            return 1
        text = f"// 有错的 FIFO，编号 {no}：由 fifo.sv 改了一处得到。错在哪里，先自己找。\n"
        (HERE / f"fifo_{name}.sv").write_text(text + good.replace(old, new), encoding="utf-8")
        print(f"fifo_{name}.sv  {no}  {note}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
