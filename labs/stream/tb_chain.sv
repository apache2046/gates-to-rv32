// 4 级 regslice 首尾相接，接到通用测试台上
`timescale 1ns/1ps
module tb_chain;
    logic       clk, rst, in_valid, in_ready, out_valid, out_ready;
    logic [7:0] in_data, out_data;

    chain #(.WIDTH(8), .N(4), .SLICE(1'b1)) dut (
        .clk, .rst, .in_valid, .in_ready, .in_data, .out_valid, .out_ready, .out_data
    );
    hs_bench #(.NAME("chain"), .LAT(4), .RATE(100), .CAP(8)) bench (.*);

    initial begin
        $dumpfile("build/chain.vcd");
        $dumpvars(0, tb_chain);
        #100000 $dumpoff;                 // 后面都是随机测试，波形不记了
    end
endmodule
