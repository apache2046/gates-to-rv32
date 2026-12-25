// 形式验证用的替身：分支预测爱猜什么猜什么（anyseq：每个周期由求解器任意取值）
module btb #(
    parameter int ENTRIES = 32
) (
    input  logic        clk,
    input  logic        rst,
    input  logic [31:0] block,
    output logic        take,
    output logic [31:0] target,
    input  logic        up_valid,
    input  logic [31:0] up_block,
    input  logic        up_taken,
    input  logic [31:0] up_target
);
    (* anyseq *) logic        any_take;
    (* anyseq *) logic [31:0] any_target;
    assign take   = any_take;
    assign target = any_target;
endmodule
