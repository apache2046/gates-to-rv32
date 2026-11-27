// 练习 5.1：上升沿检测。d 从 0 变成 1 之后的那一拍，pulse 为 1，只持续一拍。
// 提示：用一只触发器记住“上一拍的 d”，再和现在的 d 比较。
module rise (
    input  logic clk,
    input  logic rst,
    input  logic d,
    output logic pulse
);
    logic d_prev;                   // 上一拍的 d

    always_ff @(posedge clk) begin
        if (rst) d_prev <= 1'b0;
        else     d_prev <= d;
    end

    assign pulse = d;               // TODO：只在“现在是 1、上一拍是 0”时为 1
endmodule
