// 处理器加一片存储器，存储器有多大由 WORDS 决定（make speed 量“存储器变大，频率怎样变”时用）。
// 其余和 ../tb/depth_top.sv 一样。存储器用什么实现由综合工具挑：
// 读口紧挨着触发器才能用块 RAM，否则只能用查找表去拼。
`ifndef CORE
`define CORE core_pipe
`endif
module speed_top #(
    parameter int WORDS = 64
) (
    input  logic clk,
    input  logic rst,
    output logic halt,
    output logic illegal
);
    localparam int AW = $clog2(WORDS);

    rv_pkg::retire_t ret;                       // 不接出去：退休口只为验证服务，综合时会被整个删掉
    logic [31:0]     mem [WORDS];
    logic [31:0]     d_addr, d_wdata, d_rdata;
    logic [3:0]      d_wstrb;

`ifdef ONE_PORT
    logic            mem_valid, mem_ready;      // 一个口：当个周期就应答
    logic [31:0]     mem_addr, mem_wdata, mem_rdata;
    logic [3:0]      mem_wstrb;
    assign mem_ready = mem_valid;
    assign d_addr    = mem_addr;
    assign d_wdata   = mem_wdata;
    assign d_wstrb   = mem_valid ? mem_wstrb : 4'b0000;
    assign mem_rdata = d_rdata;
`else
    logic [31:0]     imem_addr, imem_rdata;
    logic [31:0]     dmem_addr, dmem_wdata, dmem_rdata;
    logic [3:0]      dmem_wstrb;
    logic            dmem_re;
    assign imem_rdata = mem[imem_addr[AW+1:2]];
    assign d_addr     = dmem_addr;
    assign d_wdata    = dmem_wdata;
    assign d_wstrb    = dmem_wstrb;
    assign dmem_rdata = d_rdata;
`endif

    `CORE #(.RESET_PC(32'd0)) dut (.*);

    assign d_rdata = mem[d_addr[AW+1:2]];
    always_ff @(posedge clk)
        for (int i = 0; i < 4; i++)
            if (d_wstrb[i]) mem[d_addr[AW+1:2]][8*i +: 8] <= d_wdata[8*i +: 8];
endmodule
