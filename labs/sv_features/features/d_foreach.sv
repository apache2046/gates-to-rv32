// @title foreach 遍历数组
// @kind  design
`ifndef ONLY_TB
module dut (input logic [31:0] w, output logic [7:0] biggest);
    logic [7:0] v [4];
    always_comb begin
        foreach (v[i]) v[i] = w[8*i +: 8];
        biggest = '0;
        foreach (v[i]) if (v[i] > biggest) biggest = v[i];
    end
endmodule
`endif

`ifndef ONLY_DUT
module tb;
    `include "check.svh"
    logic [31:0] w = 32'h12_F0_56_78;
    logic [7:0]  biggest;
    dut u (.w(w), .biggest(biggest));
    initial begin
        #1 `CHECK(biggest, 8'hF0)
        w = 32'h12_34_56_78;
        #1 `CHECK(biggest, 8'h78)
        `DONE
    end
endmodule
`endif
