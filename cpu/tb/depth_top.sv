// 量逻辑级数用的外壳：处理器加一小片存储器（64 个字）。
// 这样“取指 → 译码 → 执行 → 访存 → 写回”经过的每一段，两头都是寄存器，
// 综合工具才能量出寄存器之间最长的那条组合路径。
`ifndef CORE
`define CORE core_single
`endif
`ifndef CORE_PARAMS
`define CORE_PARAMS
`endif
module depth_top (
    input  logic clk,
    input  logic rst,
`ifdef TRAPS
    input  logic irq_software,
    input  logic irq_timer,
    input  logic irq_external,
    input  logic [63:0] mtime,
`endif
    output logic halt,
    output logic illegal
);
    localparam int WORDS = 64;

    rv_pkg::retire_t ret;                       // 不接出去：退休口只为验证服务，综合时会被整个删掉
    logic [31:0]     mem [WORDS];
    logic [31:0]     d_addr, d_wdata, d_rdata;
    logic [3:0]      d_wstrb;

`ifdef ONE_PORT
    // 一个口：当个周期就应答，也就是一个等待周期都没有的存储器
    logic            mem_valid, mem_ready;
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
    assign imem_rdata = mem[imem_addr[7:2]];
    assign d_addr     = dmem_addr;
    assign d_wdata    = dmem_wdata;
    assign d_wstrb    = dmem_wstrb;
    assign dmem_rdata = d_rdata;
`endif

    `CORE #(.RESET_PC(32'd0) `CORE_PARAMS) dut (.*);

    assign d_rdata = mem[d_addr[7:2]];
    always_ff @(posedge clk)
        for (int i = 0; i < 4; i++)
            if (d_wstrb[i]) mem[d_addr[7:2]][8*i +: 8] <= d_wdata[8*i +: 8];
endmodule
