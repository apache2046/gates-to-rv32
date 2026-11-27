// 练习 0.2 的参考答案：T 触发器 = D 触发器 + 一个异或门（再加上复位）。
module t_from_d (
    input  logic clk,
    input  logic rst,
    input  logic t,
    output logic q
);
    logic next;

    // 异或：t 为 1 时取 q 的反，t 为 0 时就是 q 自己
    assign next = rst ? 1'b0 : (q ^ t);

    ff_d u_ff (.clk (clk), .d (next), .q (q));
endmodule
