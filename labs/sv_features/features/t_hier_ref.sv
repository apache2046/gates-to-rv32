// @title 层次引用：直接看、直接改里面的信号
module leaf (input logic clk);
    logic [7:0] secret;
    initial secret = 8'd40;
    always @(posedge clk) secret <= secret + 8'd1;
endmodule
module mid (input logic clk);
    leaf l [2] (.clk(clk));
endmodule

module tb;
    `include "check.svh"
    logic clk = 0;
    mid u (.clk(clk));
    initial begin
        #1 `CHECK(u.l[1].secret, 8'd40)
        clk = 1;
        #1 `CHECK(u.l[1].secret, 8'd41)
        u.l[0].secret = 8'd99;
        #1 `CHECK(u.l[0].secret, 8'd99) `CHECK(u.l[1].secret, 8'd41)
        `DONE
    end
endmodule
