// 练习：位串行 ALU。每个周期只算出结果的一位，从最低位开始，32 个周期算完。
// 框架已经搭好，要写的是“结果的第 n 位是什么”
module alu_serial (
    input  logic             clk,
    input  logic             rst,
    input  logic             valid,          // 有活干。拉高以后 a、b、op 保持不变，直到 ready
    output logic             ready,          // 这个周期 y 有效
    input  logic [31:0]      a,
    input  logic [31:0]      b,
    input  alu_pkg::alu_op_t op,
    output logic [31:0]      y
);
    logic [4:0]  n;                          // 这个周期算第 n 位
    logic [31:0] q;                          // 已经算好的各位，从左边推进来
    logic        bit_y;                      // 结果的第 n 位
    assign ready = valid && (n == 5'd31);
    always_ff @(posedge clk) begin
        if (rst || !valid) n <= 5'd0;
        else               n <= n + 5'd1;    // 算完第 31 位，正好回到 0
        q <= {bit_y, q[31:1]};
    end

    // 第一步：与、或、异或。只看 a[n] 和 b[n]
    // 第二步：加和减。一个全加器，再要一个触发器存进位，留给下一个周期
    // 第三步：两种“小于则置 1”。它们的结果不是一位一位出来的，要等最后一位算完才知道
    // 第四步：三种移位。结果的第 n 位，是 a 的第几位？
    assign bit_y = 1'b0;

    assign y = {bit_y, q[31:1]};
endmodule
