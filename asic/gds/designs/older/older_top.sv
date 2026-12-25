// 另一颗五级流水的 RV32I（rtl/，出处见 rtl/SOURCE.txt），端口和 ../rv32 几乎一样，只有一根中断线。
// 留着它，是因为它第一次跑流程就碰上了“拿延迟单元当缓冲器”的麻烦，正文里拿它做例子。
module rv32_top (
    input  logic        clk,
    input  logic        rst,
    output logic [31:0] imem_addr,
    input  logic [31:0] imem_rdata,
    output logic [31:0] dmem_addr,
    output logic        dmem_re,
    output logic [31:0] dmem_wdata,
    output logic [3:0]  dmem_wstrb,
    input  logic [31:0] dmem_rdata,
    input  logic        irq_timer,
    output logic        halt
);
    rv_pkg::retire_t ret_unused;        // 只给验证用的退休口：没有人读，综合时会删掉
    /* verilator lint_off PINCONNECTEMPTY */
    rv32_core u_core (
        .clk, .rst,
        .imem_addr, .imem_rdata,
        .dmem_addr, .dmem_re, .dmem_wdata, .dmem_wstrb, .dmem_rdata,
        .irq_timer,
        .halt,
        .illegal (),
        .ret     (ret_unused)
    );
    /* verilator lint_on PINCONNECTEMPTY */
endmodule
