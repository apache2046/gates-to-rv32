// @title 组合逻辑循环里的 break 与 continue
// @kind  design
`ifndef ONLY_TB
module dut (input logic [7:0] x, output logic [2:0] low, output logic [3:0] even_ones);
    always_comb begin
        low = '0;
        for (int i = 0; i < 8; i++)
            if (x[i]) begin
                low = 3'(i);
                break;                               // 找到最低的 1 就停
            end
        even_ones = '0;
        for (int i = 0; i < 8; i++) begin
            if (i % 2 == 1) continue;                // 奇数位不数
            even_ones += 4'(x[i]);
        end
    end
endmodule
`endif

`ifndef ONLY_DUT
module tb;
    `include "check.svh"
    logic [7:0] x;
    logic [2:0] low;
    logic [3:0] even_ones;
    dut u (.x(x), .low(low), .even_ones(even_ones));
    initial begin
        x = 8'b1101_0100; #1 `CHECK(low, 3'd2) `CHECK(even_ones, 4'd3)
        x = 8'b1010_1010; #1 `CHECK(low, 3'd1) `CHECK(even_ones, 4'd0)
        `DONE
    end
endmodule
`endif
