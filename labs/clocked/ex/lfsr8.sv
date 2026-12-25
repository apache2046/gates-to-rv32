// 练习 lfsr8：8 位线性反馈移位寄存器。每个周期左移一位，
// 补进最低位的是 q[7]、q[5]、q[4]、q[3] 四位的异或
module lfsr8 (
    input  logic       clk,
    input  logic       rst,
    output logic [7:0] q
);
    // 有两处要改：复位值，和“下一个值”
    always_ff @(posedge clk) begin
        if (rst) q <= 8'h00;
        else     q <= q;
    end
endmodule
