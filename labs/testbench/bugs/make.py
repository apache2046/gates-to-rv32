"""重新生成本目录里“只改了一处”的错误版本：python3 -B bugs/make.py（在 labs/testbench 里运行）

每一份都由上一层的设计替换一行得到，设计改动以后重新运行一次，错误版本就跟着更新。
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FULL = "assign full  = (wr_addr == rd_addr) && (wr_ptr[AW] != rd_ptr[AW]);"
LATE = """        #(RX_BIT / 2);
        expect_q.push_back(b);                      // 到停止位的中间才记账：接收器也是这时候才算收完
        sent++;
        #(RX_BIT / 2);
"""
SEND = """        rx = 1'b0;
        #(RX_BIT);
        for (int i = 0; i < 8; i++) begin
            rx = b[i];
            #(RX_BIT);
        end
        rx = 1'b1;
""" + LATE

BUGS = [
    ("fifo.sv", "fifo_lap.sv", FULL, "assign full  = (wr_addr == rd_addr) && wr_ptr[AW] && !rd_ptr[AW];"),
    ("fifo.sv", "fifo_full32.sv", FULL, "assign full  = (wr_ptr == rd_ptr + DEPTH);"),
    ("fifo.sv", "fifo_push.sv", "assign push      = in_valid  && in_ready;", "assign push      = in_valid;"),
    ("fifo.sv", "fifo_elseif.sv", "            if (pop)  rd_ptr", "            else if (pop) rd_ptr"),
    ("fifo.sv", "fifo_deaf.sv", "assign in_ready  = !full;", "assign in_ready  = 1'b0;"),
    ("updown.sv", "updown_1.sv", "        if (rst)                             q <= 4'd0;\n        else if (load)                       q <= d;\n",
     "        if (load)                            q <= d;\n        else if (rst)                        q <= 4'd0;\n"),
    ("updown.sv", "updown_2.sv", "en && up  && q != 4'd15", "en && up"),
    ("updown.sv", "updown_3.sv", "en && !up && q != 4'd0", "en && !up"),
    ("updown.sv", "updown_4.sv", "else if (load) ", "else if (load && en) "),
    ("updown.sv", "updown_5.sv", "q != 4'd15", "q < 4'd14"),
    ("updown.sv", "updown_6.sv", "q <= q + 4'd1;", "q <= q + 4'd1 + 4'(q == 4'd7);"),
    ("updown.sv", "updown_7.sv", "q <= d;", "q <= {1'b0, d[2:0]};"),
    ("updown.sv", "updown_8.sv", "else if (en && up ", "else if (up "),
    ("updown.sv", "updown_9.sv", "else if (load) ", "else if (load && !en) "),
    ("updown.sv", "updown_10.sv", "else if (en && !up ", "else if (!up "),
    ("updown.sv", "updown_11.sv", "q <= q - 4'd1;", "q <= q - 4'd1 - 4'(q == 4'd8);"),
    ("skid.sv", "skid_1.sv", "        if (!full) kept <= in_data;", "        kept <= in_data;"),
    ("skid.sv", "skid_2.sv", "else if (out_ready) full <= 1'b0;", "else if (out_ready && !in_valid) full <= 1'b0;"),
    ("skid.sv", "skid_3.sv", "        else if (in_valid)  full <= 1'b1;\n", ""),
    ("skid.sv", "skid_4.sv", "assign out_valid = full || in_valid;", "assign out_valid = 1'b0;"),
    ("echo.sv", "echo_nowait.sv", ".valid(out_valid), .data(out_data), .ready(out_ready),", ".valid(out_valid), .data(out_data), .ready(),"),
    ("echo.sv", "echo_silent.sv", ".valid(in_valid), .data(in_data), .ready(in_ready),", ".valid(in_valid), .data(in_data), .ready(1'b1),"),
    ("echo.sv", "echo_baud.sv", "uart_tx #(.CLKS_PER_BIT(TX_CPB))", "uart_tx #(.CLKS_PER_BIT(RX_CPB))"),
    # 这一份坏的是测试台：一发起始位就记账
    ("tb_echo.sv", "tb_echo_early.sv", SEND, SEND.replace(LATE, "        #(RX_BIT);\n").replace("        rx = 1'b0;\n", "        expect_q.push_back(b);\n        sent++;\n        rx = 1'b0;\n")),
]

for design, name, old, new in BUGS:
    text = (HERE.parent / design).read_text(encoding="utf-8")
    if text.count(old) != 1:
        sys.exit(f"FAIL  {name}：{design} 里没有恰好一处 {old!r}")
    text = text.replace(old, new)
    if name == "echo_nowait.sv":                                  # 没有人给 out_ready 了：当成永远肯收
        text = text.replace("    uart_rx #(", "    assign out_ready = 1'b1;\n\n    uart_rx #(")
    (HERE / name).write_text(text, encoding="utf-8")
    print("写好", name)
