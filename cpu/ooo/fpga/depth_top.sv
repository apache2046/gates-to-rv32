// 量频率用的外壳：处理器加一小片存储器（64 个字），这样每一段组合逻辑的两头都是寄存器。
// 和双发射的外壳相比，只有访存口不同：请求当个周期就收，读的回信也当个周期就给，编号原样带回
`ifndef CORE
`define CORE core_ooo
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
    logic [31:0]     imem_addr, dreq_addr, dreq_wdata, dresp_data;
    logic [63:0]     imem_rdata, mtime;
    logic [3:0]      dreq_wstrb, dreq_id, dresp_id;
    logic            dreq_valid, dreq_we, dreq_ready, dresp_valid;

    `CORE #(.RESET_PC(32'd0) `CORE_PARAMS) dut (.*);

    assign imem_rdata  = {mem[{imem_addr[7:3], 1'b1}], mem[{imem_addr[7:3], 1'b0}]};
    assign dreq_ready  = 1'b1;
    assign dresp_valid = dreq_valid && !dreq_we;
    assign dresp_id    = dreq_id;
    assign dresp_data  = mem[dreq_addr[7:2]];
    always_ff @(posedge clk) begin
        mtime <= rst ? 64'd0 : mtime + 64'd1;
        for (int i = 0; i < 4; i++)
            if (dreq_valid && dreq_we && dreq_wstrb[i]) mem[dreq_addr[7:2]][8*i +: 8] <= dreq_wdata[8*i +: 8];
    end
endmodule
