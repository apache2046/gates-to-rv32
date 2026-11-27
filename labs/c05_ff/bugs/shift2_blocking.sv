// 写错的版本：在时序块里用了阻塞赋值 =。
// 第二行读到的 q1 已经是第一行刚写进去的新值，于是 q2 和 q1 在同一拍得到 d。
// （这里用 always 而不是 always_ff，否则有的工具会直接拒绝这种写法。）
module shift2 (
    input  logic clk,
    input  logic d,
    output logic q1,
    output logic q2
);
    always @(posedge clk) begin
        q1 = d;
        q2 = q1;
    end
endmodule
