// @title typedef enum：用名字写状态机
// @kind  design
`ifndef ONLY_TB
module dut (input logic clk, rst, x, output logic hit);
    typedef enum logic [1:0] {S0, S1, S10} state_t;
    state_t state, next;
    always_ff @(posedge clk)
        if (rst) state <= S0;
        else     state <= next;
    always_comb begin
        next = S0;
        case (state)
            S0:      if (x) next = S1;
            S1:      if (x) next = S1; else next = S10;
            S10:     if (x) next = S1;
            default: next = S0;
        endcase
    end
    assign hit = (state == S10) && x;                // 看到 101
endmodule
`endif

`ifndef ONLY_DUT
module tb;
    `include "check.svh"
    logic clk = 0, rst = 1, x = 0, hit;
    logic [11:0] in  = 12'b0101_0110_1101;           // 从左到右喂
    logic [11:0] out;
    dut u (.clk(clk), .rst(rst), .x(x), .hit(hit));
    always #5 clk = ~clk;
    initial begin
        #12 rst = 0;
        for (int i = 11; i >= 0; i--) begin
            x = in[i];
            #1 out[i] = hit;
            #9;
        end
        `CHECK(out, 12'b0001_0100_1001)
        `DONE
    end
endmodule
`endif
