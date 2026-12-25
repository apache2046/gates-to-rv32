// @title inside 运算符：值在不在一组范围里
// @kind  design
`ifndef ONLY_TB
module dut (input logic [7:0] c, output logic is_hex, is_odd4);
    assign is_hex  = c inside {[8'h30:8'h39], [8'h41:8'h46], [8'h61:8'h66]};
    assign is_odd4 = c[3:0] inside {4'b?1?1};        // ? 是“这一位不管”
endmodule
`endif

`ifndef ONLY_DUT
module tb;
    `include "check.svh"
    logic [7:0] c;
    logic is_hex, is_odd4;
    int n_hex = 0, n4 = 0;
    dut u (.c(c), .is_hex(is_hex), .is_odd4(is_odd4));
    initial begin
        for (int i = 0; i < 256; i++) begin
            c = i[7:0];
            #1 n_hex += 32'(is_hex); n4 += 32'(is_odd4);
        end
        `CHECK(n_hex, 22) `CHECK(n4, 64)
        c = 8'h47; #1 `CHECK(is_hex, 1'b0)           // 'G'
        c = 8'h66; #1 `CHECK(is_hex, 1'b1)           // 'f'
        `DONE
    end
endmodule
`endif
