// 量逻辑级数用的外壳：处理器加一小片存储器。
// 这样“取指 → 译码 → 执行 → 访存 → 写回”经过的每一段，两头都是寄存器，综合工具才能量出寄存器之间最长的那条组合路径。
`ifndef CORE
`define CORE rv32_single
`endif
module depth_top (
    input  logic clk,
    input  logic rst,
`ifdef PIPE_TRAPS
    input  logic irq_timer,
`endif
    output logic halt,
    output logic illegal
);
    localparam int WORDS = 64;

    logic [31:0] imem_addr, imem_rdata;
    logic [31:0] dmem_addr, dmem_wdata, dmem_rdata;
    logic [3:0]  dmem_wstrb;
    logic        dmem_re;
    rv_pkg::retire_t ret;                       // 不接出去：退休口只为验证服务，综合时会被整个删掉

    `CORE dut (.*);

    logic [31:0] mem [WORDS];
    assign imem_rdata = mem[imem_addr[7:2]];
    assign dmem_rdata = mem[dmem_addr[7:2]];
    always_ff @(posedge clk)
        for (int i = 0; i < 4; i++)
            if (dmem_wstrb[i]) mem[dmem_addr[7:2]][8*i +: 8] <= dmem_wdata[8*i +: 8];
endmodule
