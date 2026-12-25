// @title until 与 until_with
module tb;
    `include "check.svh"
    `include "clock.svh"
    localparam logic [0:15] R = 16'b0111_0000_0110_0110;
    localparam logic [0:15] K = 16'b0000_1000_0000_0010;
    logic req, ack;
    int   f1 = 0, f2 = 0;
    assign req = R[cyc];
    assign ack = K[cyc];
    p1: assert property (@(posedge clk) $rose(req) |-> req until ack) else f1++;
    p2: assert property (@(posedge clk) $rose(req) |-> req until_with ack) else f2++;
    initial begin
        #158 `CHECK(f1, 1)                           // 9 起头：req 在 11 放下了，ack 还没来
        `CHECK(f2, 2)                                // until_with 还要求 ack 那一拍 req 也在：1 起头的那次也不行
        `DONE
    end
endmodule
