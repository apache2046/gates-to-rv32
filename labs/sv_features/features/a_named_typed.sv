// @title sequence 与 property 的参数写上类型：logic x、int n
module tb;
    `include "check.svh"
    `include "clock.svh"
    localparam logic [0:15] A = 16'b0100_0010_0000_0000;
    localparam logic [0:15] B = 16'b0001_0000_0010_0000;
    logic a, b;
    int   fails = 0;
    assign a = A[cyc];
    assign b = B[cyc];
    sequence s_soon(logic x, int n);
        ##[1:n] x;
    endsequence
    property p_answer(logic req, logic ack);
        @(posedge clk) $rose(req) |-> s_soon(ack, 3);
    endproperty
    p: assert property (p_answer(a, b)) else fails++;
    initial begin
        #158 `CHECK(fails, 1)
        `DONE
    end
endmodule
