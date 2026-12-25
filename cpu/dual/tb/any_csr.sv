// 形式验证用的替身：中断想什么时候来就什么时候来，只有一条规矩：进了 trap，要等一条指令退休以后才许再来。
// 真的 CSR 进 trap 时会关掉中断，再打开它的也是一条指令；替身不守这条规矩，就会报出真的处理器里没有的错
// irq_cause 本该是中断的编号，这里借它把“被打断的地址”带出去：它会出现在 handler 第一条指令的退休记录里，环境再去核对
module csr #(
    parameter bit M_EXT = 1'b1
) (
    input  logic        clk,
    input  logic        rst,
    input  logic [11:0] addr,
    input  logic [1:0]  op,
    input  logic        wen,
    input  logic [31:0] src,
    input  logic        commit,
    output logic [31:0] rdata,
    output logic        bad,
    input  logic        trap,
    input  logic [31:0] trap_pc,
    input  logic [31:0] trap_cause,
    input  logic [31:0] trap_tval,
    input  logic        mret,
    output logic [31:0] trap_target,
    output logic [31:0] mepc,
    input  logic        irq_software,
    input  logic        irq_timer,
    input  logic        irq_external,
    output logic        irq_pending,
    output logic [31:0] irq_cause,
    input  logic [63:0] mtime,
    input  logic [1:0]  retired
);
    (* anyseq *) logic any_irq;
    logic                 quiet;                               // 刚进 trap，handler 一条也还没有做完
    always_ff @(posedge clk) quiet <= !rst && (trap || (quiet && retired == 2'd0));
    assign irq_pending = any_irq && !quiet;
    assign irq_cause   = {1'b1, trap_pc[30:0]};
    assign trap_target = 32'h0000_0100;
    assign mepc        = 32'd0;
    assign rdata       = 32'd0;
    assign bad         = 1'b0;
endmodule
