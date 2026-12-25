// @title throughout … [->1]：等到应答之前一直成立
module tb;
    `include "check.svh"
    `include "clock.svh"
    localparam logic [0:15] R = 16'b0111_1001_1000_1000;
    localparam logic [0:15] K = 16'b0000_1000_0010_1000;
    logic req, ack;
    int   fails = 0;
    assign req = R[cyc];
    assign ack = K[cyc];
    p: assert property (@(posedge clk) $rose(req) |-> req throughout ack[->1]) else fails++;
    initial begin
        #158 `CHECK(fails, 1)                        // 7 起头：ack 在 10 才来，req 在 9 就放下了；12 起头：当拍就有 ack，成立
        `DONE
    end
endmodule
