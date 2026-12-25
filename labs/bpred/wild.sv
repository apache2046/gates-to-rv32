// 一个胡说八道的“预测器”：跳不跳是随机的，跳到哪里也是随机的。端口和 cpu/sys/rtl/bpred.sv 一样。
// 换上它，处理器应当变得很慢，但是每条指令的结果一个字都不许变。
module bpred #(
    parameter int KIND        = 3,
    parameter int BTB_ENTRIES = 256,
    parameter int PHT_ENTRIES = 1024
) (
    input  logic                clk,
    input  logic                rst,
    input  logic [31:1]         f1_pc,
    input  logic [31:1]         f2_pc,
    input  logic                f2_fire,
    output logic                taken,
    output logic                half,
    output logic [31:0]         target,
    output sys_pkg::bp_meta_t   meta,
    input  logic                flush,
    input  sys_pkg::bp_update_t up
);
    // 线性反馈移位寄存器：每个周期一个新的 32 位数，看上去是乱的
    logic [31:0] r;
    always_ff @(posedge clk)
        r <= rst ? 32'h1234_5678 : {r[30:0], r[31] ^ r[21] ^ r[1] ^ r[0]};

    assign half   = r[2];
    // 四次里有一次说“跳”。只有一条规矩它也得守：从一个字的后半进来的时候，
    // 不许说“分支结束在前半”。前半不在执行的路上，没有哪条指令会来核对这一猜
    assign taken  = &r[1:0] && (half || !f2_pc[1]);
    assign target = r[3] ? {r[31:1], 1'b0}                      // 一半的时候指到天涯海角，
                         : {16'h8000, r[31:17], 1'b0};          // 一半的时候指在程序附近
    assign meta   = r[$bits(meta)-1:0];

    logic unused;
    assign unused = &{1'b0, f1_pc, f2_pc[31:2], f2_fire, flush, up, KIND[0], BTB_ENTRIES[0], PHT_ENTRIES[0]};
endmodule
