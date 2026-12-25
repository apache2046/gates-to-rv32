// 写回 cache 的测试台：激励、存储器和参考模型都在 dcache_bench.sv 里
`timescale 1ns/1ps
module tb_dcache_wb;
    localparam int LINES = 64, WORDS = 4;
    logic        clk, rst, req, we, ready, valid, mem_req, mem_we, mem_ack, mem_rvalid, mem_wvalid, mem_wready, miss, writeback;
    logic [31:2] addr;
    logic [3:0]  wstrb;
    logic [31:0] wdata, rdata, mem_addr, mem_rdata, mem_wdata;
    logic [11:0] low_addr;                              // 看波形用：字节地址的末三位
    assign low_addr = {addr[11:2], 2'b00};

    dcache_wb    #(.LINES(LINES), .WORDS(WORDS)) dut (.*);
    dcache_bench #(.NAME("dcache_wb"), .LINES(LINES), .WORDS(WORDS)) bench (.*);

    initial begin
        $dumpfile("build/dcache_wb.vcd");
        $dumpvars(1, tb_dcache_wb);
        $dumpvars(1, dut);
    end
endmodule
