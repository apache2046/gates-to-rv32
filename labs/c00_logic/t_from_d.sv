// 练习 0.2：手头只有 D 触发器（ffzoo.sv 里的 ff_d），用它加一点组合逻辑搭出 T 触发器：
// t 为 1 时每个时钟沿翻转一次，t 为 0 时保持；rst 为 1 时在时钟沿清零。
// 提示：先想清楚“下一个值”是什么，把它接到 ff_d 的 d 上。
module t_from_d (
    input  logic clk,
    input  logic rst,
    input  logic t,
    output logic q
);
    logic next;

    // TODO：next 应该是什么？现在这一行是错的
    assign next = 1'b0;

    ff_d u_ff (.clk (clk), .d (next), .q (q));
endmodule
