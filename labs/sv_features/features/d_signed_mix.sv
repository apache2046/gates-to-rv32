// @title 有符号与无符号混算：>>> 和 < 的规则
// @kind  design
`ifndef ONLY_TB
module dut (input logic signed [7:0] a, input logic [7:0] u, output logic [7:0] sra, mixed, output logic lt_mix, lt_s);
    assign sra    = a >>> 2;                         // 有符号：补符号位
    assign mixed  = (a >>> 2) + (u - u);             // 式子里混进一个无符号数，整个式子都变成无符号：补 0
    assign lt_mix = a < u;                           // 也按无符号比
    assign lt_s   = a < $signed(u);
endmodule
`endif

`ifndef ONLY_DUT
module tb;
    `include "check.svh"
    logic signed [7:0] a = -8'sd16;                  // F0
    logic [7:0] u1 = 8'd3, sra, mixed;
    logic lt_mix, lt_s;
    dut u (.a(a), .u(u1), .sra(sra), .mixed(mixed), .lt_mix(lt_mix), .lt_s(lt_s));
    initial begin
        #1 `CHECK(sra, 8'hFC) `CHECK(mixed, 8'h3C) `CHECK(lt_mix, 1'b0) `CHECK(lt_s, 1'b1)
        `DONE
    end
endmodule
`endif
