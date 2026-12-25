// 和 tb_dcache_wb.sv 相同的测试台，换成练习里的模块；另外限制周期数
`timescale 1ns/1ps
module tb_evict;
    localparam int LINES = 64, WORDS = 4;
    logic        clk, rst, req, we, ready, valid, mem_req, mem_we, mem_ack, mem_rvalid, mem_wvalid, mem_wready, miss, writeback;
    logic [31:2] addr;
    logic [3:0]  wstrb;
    logic [31:0] wdata, rdata, mem_addr, mem_rdata, mem_wdata;
    logic [31:0] byte_addr;
    assign byte_addr = {addr, 2'b00};
    evict        #(.LINES(LINES), .WORDS(WORDS)) dut (.*);
    dcache_bench #(.NAME("evict"), .LINES(LINES), .WORDS(WORDS), .MAX_CYCLES(`MOST)) bench (.*);
    initial begin
        $dumpfile("build/evict.vcd");
        $dumpvars(1, tb_evict);
        $dumpvars(1, dut);
    end
endmodule
