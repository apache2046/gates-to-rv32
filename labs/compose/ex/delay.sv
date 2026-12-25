// 练习 delay：把 in_valid 和 in_data 一起推迟 N 个周期。N = 0 就是直接连过去，一个触发器也不用。
//   out_valid 是 0 的时候，out_data 是什么都行。
module delay #(
    parameter int W = 8,
    parameter int N = 3
) (
    input  logic         clk,
    input  logic         rst,
    input  logic         in_valid,
    input  logic [W-1:0] in_data,
    output logic         out_valid,
    output logic [W-1:0] out_data
);
    // 骨架不管 N 是几，都只推迟一个周期
    always_ff @(posedge clk) begin
        if (rst) out_valid <= 1'b0;
        else     out_valid <= in_valid;
        out_data <= in_data;
    end
endmodule
