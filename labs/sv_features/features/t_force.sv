// @title force / release：从外面按住一个信号
module dut (input logic clk, output logic [3:0] n, output logic top);
    initial n = 0;
    always @(posedge clk) n <= n + 4'd1;
    assign top = (n == 4'd15);
endmodule

module tb;
    `include "check.svh"
    logic clk = 0, top;
    logic [3:0] n;
    dut u (.clk(clk), .n(n), .top(top));
    always #5 clk = ~clk;
    initial begin
        #12 `CHECK(n, 4'd1)
        force u.n = 4'd15;                           // 不用等 15 拍
        #1 `CHECK(top, 1'b1)
        #10 `CHECK(n, 4'd15)                         // 时钟来了也不动
        release u.n;
        #10 `CHECK(n, 4'd0)                          // 松手后从 15 接着走
        `DONE
    end
endmodule
