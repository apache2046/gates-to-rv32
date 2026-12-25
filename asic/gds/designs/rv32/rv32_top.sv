// 做成版图的顶层：处理器核 core_trap（cpu/trap/core_trap.sv），加上给三根中断线用的同步器。
// 取指和访存的存储器都在外面，32 个寄存器用触发器搭。
// 核里还有两个只为验证服务的口（illegal 和退休口 ret），这里空着不接：没有人用，综合工具就会把专为它们服务的逻辑和触发器一并删掉。
module rv32_top #(
    parameter bit SYNC_IRQ = 1'b1       // 0：中断脚直接接进核里。只用来重现正文里那次过不去的时序
) (
    input  logic        clk,
    input  logic        rst,
    // 取指：给地址，同一个周期里外面把指令送回来
    output logic [31:0] imem_addr,
    input  logic [31:0] imem_rdata,
    // 访存
    output logic [31:0] dmem_addr,
    output logic        dmem_re,
    output logic [31:0] dmem_wdata,
    output logic [3:0]  dmem_wstrb,
    input  logic [31:0] dmem_rdata,
    // 三根中断线，和遇到 ebreak 后的停机信号
    input  logic        irq_software,
    input  logic        irq_timer,
    input  logic        irq_external,
    output logic        halt
);
    // 中断脚从芯片外面来，什么时候变和 clk 没有关系，要先过两级触发器
    logic [2:0] irq;                    // {external, timer, software}
    if (SYNC_IRQ) begin : g_sync
        logic [2:0] meta;
        always_ff @(posedge clk) begin
            meta <= {irq_external, irq_timer, irq_software};
            irq  <= meta;
        end
    end else begin : g_raw
        assign irq = {irq_external, irq_timer, irq_software};
    end

    /* verilator lint_off PINCONNECTEMPTY */
    core_trap u_core (
        .clk, .rst,
        .imem_addr, .imem_rdata,
        .dmem_addr, .dmem_re, .dmem_wdata, .dmem_wstrb, .dmem_rdata,
        .irq_software (irq[0]), .irq_timer (irq[1]), .irq_external (irq[2]),
        .mtime   (64'd0),               // 定时器的时间要 64 个引脚，不值得：CSR time 恒为 0，计时用 mcycle
        .halt,
        .illegal (),
        .ret     ()
    );
    /* verilator lint_on PINCONNECTEMPTY */
endmodule
