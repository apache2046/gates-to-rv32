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
    logic        armed, was;
    logic [15:0] left;                          // 还差几次
    logic        hit;
    assign hit = match && (arm || !was);        // 刚开始记的时候，不管之前是什么
    always_ff @(posedge clk) begin
        was  <= match;
        fire <= 1'b0;
        if (rst) begin
            armed <= 1'b0;
        end else if (arm) begin
            armed <= !(hit && n <= 16'd1);
            fire  <= hit && n <= 16'd1;
            left  <= ((n == 16'd0) ? 16'd1 : n) - 16'(hit);
        end else if (armed && hit) begin
            left  <= left - 16'd1;
            fire  <= (left == 16'd1);
            armed <= (left != 16'd1);
        end
    end
endmodule
