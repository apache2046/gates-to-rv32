// 综合用的外壳：就是处理器本身，只是不把退休口 ret 接出去。
// 退休口只为验证服务，真正的芯片里没有；不接出去，综合工具就会把只为它服务的逻辑和触发器一并删掉。
`ifndef CORE
`define CORE rv32_single
`endif
module core_top (
    input  logic        clk,
    input  logic        rst,
    output logic [31:0] imem_addr,
    input  logic [31:0] imem_rdata,
    output logic [31:0] dmem_addr,
    output logic        dmem_re,
    output logic [31:0] dmem_wdata,
    output logic [3:0]  dmem_wstrb,
    input  logic [31:0] dmem_rdata,
`ifdef PIPE_TRAPS
    input  logic        irq_timer,
`endif
    output logic        halt,
    output logic        illegal
);
    rv_pkg::retire_t ret;

    `CORE dut (.*);
endmodule
