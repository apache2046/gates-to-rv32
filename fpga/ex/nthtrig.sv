// 触发计数：错误常常不在第一次，而在第一百次。开始记以后，条件第 n 次出现时才触发。
//   “出现一次” = match 从 0 变 1。连着几个周期都是 1，只算一次；arm 的那个周期 match 已经是 1，也算一次
//   n = 0 当作 1。触发过了就不再触发，等下一次 arm
module nthtrig (
    input  logic        clk,
    input  logic        rst,
    input  logic        arm,                    // 一个周期的 1：重新开始数，n 在这时候有效
    input  logic [15:0] n,
    input  logic        match,
    output logic        fire                    // 第 n 次出现的下一个周期，给一个周期的 1
);
    // 现在是条件一成立就触发。改成数到第 n 次
    logic armed;
    always_ff @(posedge clk) begin
        fire  <= !rst && (armed || arm) && match;
        armed <= !rst && (arm || (armed && !match));
    end

    logic unused;
    assign unused = &{1'b0, n};
endmodule
