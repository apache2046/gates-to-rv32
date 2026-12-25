// 只有一个存储器端口的处理器，接一片真正能放进块 RAM 的存储器：4 KiB，同步读，每次访问等一个周期。
// make fpga-ice40 BRAM=1 用它来量“一台能装下几百行程序的小计算机”要多少资源、能跑多快。
`ifndef CORE
`define CORE core_multi
`endif
`ifndef CORE_PARAMS
`define CORE_PARAMS
`endif
module bram_top (
    input  logic clk,
    input  logic rst,
    output logic halt,
    output logic illegal
);
    localparam int WORDS = 1024;

    rv_pkg::retire_t ret;                       // 不接出去：退休口只为验证服务
    logic            mem_valid, mem_ready;
    logic [31:0]     mem_addr, mem_wdata, mem_rdata;
    logic [3:0]      mem_wstrb;

    `CORE #(.RESET_PC(32'd0) `CORE_PARAMS) dut (.*);

    // 请求来的那个周期，把地址交给 RAM；沿之后数据出来，同时报告“好了”
    logic [31:0] mem [WORDS];
    always_ff @(posedge clk) begin
        mem_ready <= !rst && mem_valid && !mem_ready;
        mem_rdata <= mem[mem_addr[11:2]];
        for (int i = 0; i < 4; i++)
            if (mem_valid && mem_wstrb[i]) mem[mem_addr[11:2]][8*i +: 8] <= mem_wdata[8*i +: 8];
    end
endmodule
