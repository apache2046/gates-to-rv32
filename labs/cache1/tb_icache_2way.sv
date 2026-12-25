// 两路组相联 cache 的测试台：和直接映射的共用 icache_bench.sv，只是参考模型换成两路 LRU
`timescale 1ns/1ps
module tb_icache_2way;
    localparam int LINES = 64, WORDS = 4;
    logic        clk, rst, req, ready, valid, mem_req, mem_ack, mem_rvalid, miss;
    logic [31:2] addr;
    logic [31:0] rdata, mem_addr, mem_rdata;

    icache_2way  #(.LINES(LINES), .WORDS(WORDS)) dut (.*);
    icache_bench #(.NAME("icache_2way"), .LINES(LINES), .WORDS(WORDS), .WAYS(2)) bench (.*);

    initial begin
        $dumpfile("build/icache_2way.vcd");
        $dumpvars(1, tb_icache_2way);
        $dumpvars(1, dut);
    end
endmodule
