// 两格的 skid buffer，接到通用测试台上
`timescale 1ns/1ps
module tb_regslice;
    logic       clk, rst, in_valid, in_ready, out_valid, out_ready;
    logic [7:0] in_data, out_data;

    regslice #(.WIDTH(8)) dut (
        .clk, .rst, .in_valid, .in_ready, .in_data, .out_valid, .out_ready, .out_data
    );
    hs_bench #(.NAME("regslice"), .LAT(1), .RATE(100), .CAP(2)) bench (.*);

    initial begin
        $dumpfile("build/regslice.vcd");
        $dumpvars(0, tb_regslice);
        #100000 $dumpoff;                 // 后面都是随机测试，波形不记了
    end
endmodule
