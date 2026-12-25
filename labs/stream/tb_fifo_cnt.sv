// 计数器版的 FIFO，深度 5，不是 2 的幂，接到通用测试台上
`timescale 1ns/1ps
module tb_fifo_cnt;
    logic       clk, rst, in_valid, in_ready, out_valid, out_ready;
    logic [7:0] in_data, out_data;

    fifo_cnt #(.WIDTH(8), .DEPTH(5)) dut (
        .clk, .rst, .in_valid, .in_ready, .in_data, .out_valid, .out_ready, .out_data, .count()
    );
    hs_bench #(.NAME("fifo_cnt"), .LAT(1), .RATE(100), .CAP(5)) bench (.*);

    initial begin
        $dumpfile("build/fifo_cnt.vcd");
        $dumpvars(0, tb_fifo_cnt);
        #100000 $dumpoff;                 // 后面都是随机测试，波形不记了
    end
endmodule
