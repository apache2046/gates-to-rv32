// @title 函数里的 return 和局部变量
// @kind  design
`ifndef ONLY_TB
module dut (input logic [7:0] x, output logic [3:0] lz);
    function automatic logic [3:0] leading_zeros(input logic [7:0] v);
        for (int i = 7; i >= 0; i--)
            if (v[i]) return 4'(7 - i);
        return 4'd8;
    endfunction
    assign lz = leading_zeros(x);
endmodule
`endif

`ifndef ONLY_DUT
module tb;
    `include "check.svh"
    logic [7:0] x;
    logic [3:0] lz;
    dut u (.x(x), .lz(lz));
    initial begin
        x = 8'h80; #1 `CHECK(lz, 4'd0)
        x = 8'h13; #1 `CHECK(lz, 4'd3)
        x = 8'h00; #1 `CHECK(lz, 4'd8)
        `DONE
    end
endmodule
`endif
