// 一格的缓冲，空了才收，接到通用测试台上
`timescale 1ns/1ps
module tb_halfbuf;
    logic       clk, rst, in_valid, in_ready, out_valid, out_ready;
    logic [7:0] in_data, out_data;

    halfbuf #(.WIDTH(8)) dut (
        .clk, .rst, .in_valid, .in_ready, .in_data, .out_valid, .out_ready, .out_data
    );
    hs_bench #(.NAME("halfbuf"), .LAT(1), .RATE(50), .CAP(1)) bench (.*);

    initial begin
        $dumpfile("build/halfbuf.vcd");
        $dumpvars(0, tb_halfbuf);
        #100000 $dumpoff;                 // 后面都是随机测试，波形不记了
    end
endmodule
