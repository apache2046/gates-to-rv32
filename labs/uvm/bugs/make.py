#!/usr/bin/env python3
"""生成本目录下“只改了一处”的有错的倒计时器和脉宽调制器：python3 -B bugs/make.py"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

# （设计，文件名，编号，说明，原来的文字，改成的文字）。说明只写在这里，不写进生成的文件
BUGS = [
    ("tmr", "reset", "错误 1", "LOAD 的复位值写错了", "            load  <= 16'h00FF;", "            load  <= 16'h0000;"),
    ("tmr", "load8", "错误 2", "LOAD 的高 8 位写不进去",
     "if (wr && sel == 3'd1) load <= req_wdata[15:0];", "if (wr && sel == 3'd1) load <= {load[15:8], req_wdata[7:0]};"),
    ("tmr", "alias", "错误 3", "写的地址少看了一位，往 ID（0x10）写会改到 CTRL（0x00）",
     "if (wr && sel == 3'd0) begin", "if (wr && sel[1:0] == 2'd0) begin"),
    ("tmr", "w1c", "错误 4", "往 STATUS 写什么都会清零，写 0 也清",
     "else if (wr && sel == 3'd3 && req_wdata[0])   done <= 1'b0;", "else if (wr && sel == 3'd3)                   done <= 1'b0;"),
    ("tmr", "lost", "错误 5", "硬件置 1 和软件清零撞在同一个周期时，清零占了上风，事件丢了",
     "            if (hit_zero)                                 done <= 1'b1;\n"
     "            else if (wr && sel == 3'd3 && req_wdata[0])   done <= 1'b0;",
     "            if (wr && sel == 3'd3 && req_wdata[0])        done <= 1'b0;\n"
     "            else if (hit_zero)                            done <= 1'b1;"),
    ("pwm", "duty", "错误 甲", "DUTY 的复位值写错了", "            duty   <= 8'h80;", "            duty   <= 8'h08;"),
    ("pwm", "bit7", "错误 乙", "PERIOD 的最高位写不进去", "period <= req_wdata[7:0];", "period <= {period[7], req_wdata[6:0]};"),
]


def main() -> int:
    for dut, name, no, note, old, new in BUGS:
        good = (HERE.parent / f"{dut}.sv").read_text(encoding="utf-8")
        if good.count(old) != 1:
            print(f"{dut}_{name}: 要替换的文字在 {dut}.sv 里出现了 {good.count(old)} 次，应为 1 次")
            return 1
        head = f"// 有错的 {dut}，{no}：由 {dut}.sv 改了一处得到。错在哪里，先自己找。\n"
        (HERE / f"{dut}_{name}.sv").write_text(head + good.replace(old, new), encoding="utf-8")
        print(f"{dut}_{name}.sv  {no}  {note}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
