// 把 vending 放进每一个状态，三种情形（不投、5 角、1 元）各试一次，打印它走到哪里（make table-vending）。
// 每行：T 状态 投币 下一个状态 vend change
`timescale 1ns/1ps
module tb_vendtable;
    logic       clk = 1'b0, rst, coin5, coin10, vend, change;
    logic [2:0] code;
    string      from_state;

    vending dut (.clk, .rst, .coin5, .coin10, .vend, .change);

    always #5 clk = ~clk;

    initial begin
        rst = 1'b1; coin5 = 1'b0; coin10 = 1'b0;
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        for (int s = 0; s < 5; s++) begin
            for (int c = 0; c <= 10; c += 5) begin
                @(negedge clk);
                code = 3'(s);
                $deposit(dut.state, code);
                coin5 = (c == 5); coin10 = (c == 10);
                #1 from_state = dut.state.name();
                @(posedge clk); #1;
                $display("T %s %0d %s %b %b", from_state, c, dut.state.name(), vend, change);
            end
        end
        $finish;
    end
endmodule
