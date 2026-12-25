// 练习 edges：把电平的变化变成脉冲。d 是已经和 clk 同步的信号
//   rise：d 刚从 0 变成 1 的那个周期为 1        fall：刚从 1 变成 0 的那个周期为 1
//   both：两种变化都算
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

    // 下面三行都是错的，换成正确的式子。只用 d 和 d_prev
    assign rise = d;
    assign fall = d_prev;
    assign both = 1'b0;
endmodule
