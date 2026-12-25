// 直接映射 cache 的测试台：激励、存储器和参考模型都在 icache_bench.sv 里
`timescale 1ns/1ps
module tb_icache_dm;
    localparam int LINES = 64, WORDS = 4;
    logic        clk, rst, req, ready, valid, mem_req, mem_ack, mem_rvalid, miss;
    logic [31:2] addr;
    logic [31:0] rdata, mem_addr, mem_rdata;
    logic [31:0] pc;                                    // 看波形用：完整的字节地址
    assign pc = {addr, 2'b00};

    icache_dm    #(.LINES(LINES), .WORDS(WORDS)) dut (.*);
    icache_bench #(.NAME("icache_dm"), .LINES(LINES), .WORDS(WORDS), .WAYS(1)) bench (.*);

    initial begin
        $dumpfile("build/icache_dm.vcd");
        $dumpvars(1, tb_icache_dm);
        $dumpvars(1, dut);
    end
endmodule
