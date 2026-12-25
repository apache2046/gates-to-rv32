// @title 有名字、带参数的 sequence 与 property（参数不写类型）
module tb;
    `include "check.svh"
    `include "clock.svh"
    localparam logic [0:15] A = 16'b0100_0010_0000_0000;
    localparam logic [0:15] B = 16'b0001_0000_0010_0000;
    logic a, b;
    int   fails = 0;
    assign a = A[cyc];
    assign b = B[cyc];
    sequence s_soon(x);
        ##[1:3] x;
    endsequence
    property p_answer(req, ack);
        @(posedge clk) $rose(req) |-> s_soon(ack);
    endproperty
    p: assert property (p_answer(a, b)) else fails++;
    initial begin
        #158 `CHECK(fails, 1)                        // 1→3 可以，6→10 超过 3 拍
        `DONE
    end
endmodule
