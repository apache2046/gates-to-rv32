// 路上各有 2 级寄存器的一条线，给 8 个名额，正好跑满：整条线（credit_link）接到通用测试台上
`timescale 1ns/1ps
module tb_credit;
    logic       clk, rst, in_valid, in_ready, out_valid, out_ready;
    logic [7:0] in_data, out_data;

    credit_link #(.WIDTH(8), .CREDITS(8), .LAT(2)) dut (.*);
    hs_bench #(.NAME("credit_link"), .LAT(4), .RATE(100), .CAP(8)) bench (.*);

    initial begin
        $dumpfile("build/credit.vcd");
        $dumpvars(0, tb_credit);
        #100000 $dumpoff;                 // 后面都是随机测试，波形不记了
    end
endmodule
