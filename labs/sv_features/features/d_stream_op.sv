// @title 流操作符 {<<{x}} 与 {<<8{x}}：按位、按字节倒序
// @kind  design
`ifndef ONLY_TB
module dut (input logic [31:0] x, output logic [31:0] bitrev, byterev);
    assign bitrev  = {<<{x}};
    assign byterev = {<<8{x}};
endmodule
`endif

`ifndef ONLY_DUT
module tb;
    `include "check.svh"
    logic [31:0] x = 32'h1234_5678, bitrev, byterev;
    dut u (.x(x), .bitrev(bitrev), .byterev(byterev));
    initial begin
        #1 `CHECK(bitrev, 32'h1E6A_2C48) `CHECK(byterev, 32'h7856_3412)
        `DONE
    end
endmodule
`endif
