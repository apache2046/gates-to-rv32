// @title 非打包数组当端口：input logic [7:0] a [4]
// @kind  design
`ifndef ONLY_TB
module summer (input logic [7:0] a [4], output logic [9:0] s);
    always_comb begin
        s = '0;
        for (int i = 0; i < 4; i++) s += 10'(a[i]);
    end
endmodule

module dut (input logic [31:0] w, output logic [9:0] s);
    logic [7:0] v [4];
    always_comb for (int i = 0; i < 4; i++) v[i] = w[8*i +: 8];
    summer u (.a(v), .s(s));
endmodule
`endif

`ifndef ONLY_DUT
module tb;
    `include "check.svh"
    logic [31:0] w = 32'hFF_FF_FF_03;
    logic [9:0]  s;
    dut u (.w(w), .s(s));
    initial begin
        #1 `CHECK(s, 10'd768)
        w = 32'h01_02_03_04;
        #1 `CHECK(s, 10'd10)
        `DONE
    end
endmodule
`endif
