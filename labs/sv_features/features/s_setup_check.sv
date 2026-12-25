// @title 时序检查 $setup：数据离时钟沿太近要报告
// @ivflags -gspecify
module ff (input logic clk, d, output logic q);
    logic late = 0;                                  // 违例时工具会翻转它
    int   bad  = 0;
    always @(posedge clk) q <= d;
    always @(late) if ($time > 0) bad++;
    specify
        $setup(d, posedge clk, 3, late);
    endspecify
endmodule

module tb;
    `include "check.svh"
    logic clk = 0, d = 0, q;
    ff u (.clk(clk), .d(d), .q(q));
    initial begin
        #10 d = 1;
        #5  clk = 1;                                 // 提前 5：够
        #5  clk = 0; #4 d = 0;
        #1  clk = 1;                                 // 只提前 1：不够
        #5  `CHECK(u.bad, 1)
        `DONE
    end
endmodule
