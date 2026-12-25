// 里程碑 4：把一个结果写成一行字符，最后一个是换行（8'h0a）。
module print (
    input  logic              clk,
    input  logic              rst,
    input  logic              in_valid,
    output logic              in_ready,
    input  calc_pkg::result_t in_result,
    output logic              out_valid,
    input  logic              out_ready,
    output logic [7:0]        out_char
);
    assign in_ready  = 1'b1;                // 换成你的电路
    assign out_valid = 1'b0;
    assign out_char  = 8'd0;
endmodule
