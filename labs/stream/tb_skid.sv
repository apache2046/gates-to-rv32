// skid buffer：平时直接穿过去，所以延迟是 0，接到通用测试台上
`timescale 1ns/1ps
module tb_skid;
    logic       clk, rst, in_valid, in_ready, out_valid, out_ready;
    logic [7:0] in_data, out_data;

    skid #(.WIDTH(8)) dut (
        .clk, .rst, .in_valid, .in_ready, .in_data, .out_valid, .out_ready, .out_data
    );
    hs_bench #(.NAME("skid"), .LAT(0), .RATE(100), .CAP(1)) bench (.*);

    initial begin
        $dumpfile("build/skid.vcd");
        $dumpvars(0, tb_skid);
        #100000 $dumpoff;                 // 后面都是随机测试，波形不记了
    end
endmodule
