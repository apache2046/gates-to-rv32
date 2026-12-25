// 里程碑 3：算一道题。从收下题目到交出结果，不超过 64 个周期。
// status 不是 OK 的题不用算，把 status 原样传下去。逐位的乘法器 mulseq 和除法器 divseq（labs/fsmd）已经带上了。
module compute (
    input  logic              clk,
    input  logic              rst,
    input  logic              in_valid,
    output logic              in_ready,
    input  calc_pkg::job_t    in_job,
    output logic              out_valid,
    input  logic              out_ready,
    output calc_pkg::result_t out_result
);
    assign in_ready   = 1'b1;               // 换成你的电路
    assign out_valid  = 1'b0;
    assign out_result = '0;
endmodule
