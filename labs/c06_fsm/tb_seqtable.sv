// 打印 seq101 的完整状态转移表（make seqtable），供网页里的状态机小部件使用。
// 用一段能走遍全部“状态 × 输入”组合的输入序列，每拍记下：当前状态、输入、下一个状态、到达后的 hit。
`timescale 1ns/1ps
module tb_seqtable;
    logic clk = 1'b0, rst, din, hit;
    string from_state;
    seq101 dut (.*);
    always #5 clk = ~clk;

    task automatic feed(input logic b);
        @(negedge clk) din = b;
        from_state = dut.state.name();
        @(posedge clk); #1;
        $display("T %s %b %s %b", from_state, b, dut.state.name(), hit);
    endtask

    initial begin
        rst = 1'b1; din = 1'b0;
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        //   IDLE-0 IDLE-1 S1-1 S1-0 S10-1 S101-1 S1-0 S10-0 IDLE-1 S1-0 S10-1 S101-0
        feed(0); feed(1); feed(1); feed(0); feed(1); feed(1); feed(0); feed(0); feed(1); feed(0); feed(1); feed(0);
        $finish;
    end
endmodule
