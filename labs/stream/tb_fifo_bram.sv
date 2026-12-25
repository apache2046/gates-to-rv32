// 块 RAM 版的 FIFO：刚写进去的数要多等一个周期，接到通用测试台上
`timescale 1ns/1ps
module tb_fifo_bram;
    logic       clk, rst, in_valid, in_ready, out_valid, out_ready;
    logic [7:0] in_data, out_data;

    fifo_bram #(.WIDTH(8), .DEPTH(16)) dut (
        .clk, .rst, .in_valid, .in_ready, .in_data, .out_valid, .out_ready, .out_data
    );
    hs_bench #(.NAME("fifo_bram"), .LAT(2), .RATE(100), .CAP(16)) bench (.*);

    initial begin
        $dumpfile("build/fifo_bram.vcd");
        $dumpvars(0, tb_fifo_bram);
        #100000 $dumpoff;                 // 后面都是随机测试，波形不记了
    end
endmodule
