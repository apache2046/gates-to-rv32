// 把 seq101 放进每一个状态，各喂一次 0 和 1，打印它走到哪里、到了之后 hit 是几（make table-seq101）。
// 每行：T 状态 输入 下一个状态 hit。网页里“一位一位地喂”那个部件用的就是这张表。
`timescale 1ns/1ps
module tb_seqtable;
    logic       clk = 1'b0, rst, din, hit;
    logic [1:0] code;
    string      from_state;

    seq101 dut (.clk, .rst, .din, .hit);

    always #5 clk = ~clk;

    initial begin
        rst = 1'b1; din = 1'b0;
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        for (int s = 0; s < 4; s++) begin
            for (int b = 0; b < 2; b++) begin
                @(negedge clk);
                code = 2'(s);
                $deposit(dut.state, code);      // 直接把状态寄存器改成想看的那个状态
                din = 1'(b);
                #1 from_state = dut.state.name();
                @(posedge clk); #1;
                $display("T %s %b %s %b", from_state, din, dut.state.name(), hit);
            end
        end
        $finish;
    end
endmodule
