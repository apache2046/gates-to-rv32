// 量逻辑级数和频率用的外壳：处理器加一小片存储器（64 个字），这样每一段组合逻辑的两头都是寄存器。
// 和 cpu/tb/depth_top.sv 相比，取指口一次读两个字
`ifndef CORE
`define CORE core_dual
`endif
`ifndef CORE_PARAMS
`define CORE_PARAMS
`endif
module depth_top (
    input  logic clk,
    input  logic rst,
    input  logic irq_software,
    input  logic irq_timer,
    input  logic irq_external,
    output logic halt,
    output logic illegal
);
    localparam int WORDS = 64;

    rv_pkg::retire_t ret0, ret1;                // 退休口和性能计数都不接出去：只为测试台服务
    perf_t           perf;
    logic [31:0]     mem [WORDS];
    logic [31:0]     imem_addr, dmem_addr, dmem_wdata, dmem_rdata;
    logic [63:0]     imem_rdata, mtime;
    logic [3:0]      dmem_wstrb;
    logic            dmem_re, dmem_ready;

    `CORE #(.RESET_PC(32'd0) `CORE_PARAMS) dut (.*);

    assign imem_rdata = {mem[{imem_addr[7:3], 1'b1}], mem[{imem_addr[7:3], 1'b0}]};
    assign dmem_rdata = mem[dmem_addr[7:2]];
    assign dmem_ready = 1'b1;
    always_ff @(posedge clk) begin
        mtime <= rst ? 64'd0 : mtime + 64'd1;
        for (int i = 0; i < 4; i++)
            if (dmem_wstrb[i]) mem[dmem_addr[7:2]][8*i +: 8] <= dmem_wdata[8*i +: 8];
    end
endmodule
