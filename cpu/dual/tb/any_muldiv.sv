// 形式验证用的替身：乘除部件想算多久算多久，结果任意。只查结果有没有送到该去的地方
module muldiv (
    input  logic        clk,
    input  logic        rst,
    input  logic        valid,
    input  logic        go,
    input  logic [2:0]  funct3,
    input  logic [31:0] a,
    input  logic [31:0] b,
    output logic        busy,
    output logic [31:0] result
);
    (* anyseq *) logic        any_busy;
    (* anyseq *) logic [31:0] any_result;
    logic [31:0] held;
    assign busy = valid && any_busy;
    always_ff @(posedge clk) if (go) held <= any_result;       // 指令停在 MEM 段的时候，结果不能变
    assign result = held;
endmodule
