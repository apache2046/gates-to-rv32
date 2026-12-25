// 综合用的外壳：就是处理器本身，只是不把退休口和性能计数接出去。
// 那两样只为测试台服务，不接出去，综合工具就会把只为它们服务的逻辑和触发器一并删掉。
`ifndef CORE
`define CORE core_dual
`endif
`ifndef CORE_PARAMS
`define CORE_PARAMS
`endif
module synth_top (
    input  logic        clk,
    input  logic        rst,
    output logic [31:0] imem_addr,
    input  logic [63:0] imem_rdata,
    output logic [31:0] dmem_addr,
    output logic        dmem_re,
    output logic [31:0] dmem_wdata,
    output logic [3:0]  dmem_wstrb,
    input  logic [31:0] dmem_rdata,
    input  logic        dmem_ready,
    input  logic        irq_software,
    input  logic        irq_timer,
    input  logic        irq_external,
    input  logic [63:0] mtime,
    output logic        halt,
    output logic        illegal
);
    rv_pkg::retire_t ret0, ret1;
    perf_t           perf;

    `CORE #(.RESET_PC(32'd0) `CORE_PARAMS) dut (.*);
endmodule
