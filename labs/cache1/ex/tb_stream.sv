// 练习 stream 的测试台：和 tb_icache_dm.sv 一样的激励和检查，另外限制总的周期数
`timescale 1ns/1ps
module tb_stream;
    localparam int LINES = 64, WORDS = 4;
    logic        clk, rst, req, ready, valid, mem_req, mem_ack, mem_rvalid, miss;
    logic [31:2] addr;
    logic [31:0] rdata, mem_addr, mem_rdata;

    stream       #(.LINES(LINES), .WORDS(WORDS)) dut (.*);
    icache_bench #(.NAME("stream"), .LINES(LINES), .WORDS(WORDS), .WAYS(1), .MAX_CYCLES(106000)) bench (.*);

    initial begin
        $dumpfile("build/stream.vcd");
        $dumpvars(1, tb_stream);
        $dumpvars(1, dut);
    end
endmodule
