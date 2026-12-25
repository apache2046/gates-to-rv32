// 把电平的变化变成脉冲。d 是已经和 clk 同步的信号
module edges (
    input  logic clk,
    input  logic rst,
    input  logic d,
    output logic rise,
    output logic fall,
    output logic both
);
    logic d_prev;                        // 上一个周期的 d
    always_ff @(posedge clk) begin
        if (rst) d_prev <= 1'b0;
        else     d_prev <= d;
    end

    assign rise = d && !d_prev;          // 现在是 1，上个周期是 0
    assign fall = !d && d_prev;          // 反过来
    assign both = d ^ d_prev;            // 两个周期不一样
endmodule
