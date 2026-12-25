// 两份数据合成一份：都到齐了才往下送，而且一起收下
module join2 #(
    parameter int WIDTH = 8
) (
    input  logic               a_valid,
    output logic               a_ready,
    input  logic [WIDTH-1:0]   a_data,
    input  logic               b_valid,
    output logic               b_ready,
    input  logic [WIDTH-1:0]   b_data,
    output logic               out_valid,
    input  logic               out_ready,
    output logic [2*WIDTH-1:0] out_data
);
    assign out_valid = a_valid && b_valid;
    assign out_data  = {b_data, a_data};
    assign a_ready   = out_ready && b_valid;   // 对方没到，自己也不能走
    assign b_ready   = out_ready && a_valid;
endmodule
