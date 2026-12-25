// 练习 bcd：一位十进制计数器。en 为 1 的周期加 1，数到 9 之后回到 0；
// carry：这个周期结束时要从 9 回到 0，高一位该加 1 了
module bcd (
    input  logic       clk,
    input  logic       rst,
    input  logic       en,
    output logic [3:0] q,
    output logic       carry
);
    // 现在它还是一个数到 15 的二进制计数器，carry 也没有写。不许例化 modn，自己写
    always_ff @(posedge clk) begin
        if (rst)     q <= 4'd0;
        else if (en) q <= q + 4'd1;
    end

    assign carry = 1'b0;
endmodule
