// 8 位线性反馈移位寄存器。每个周期左移一位，补进最低位的是 q[7]、q[5]、q[4]、q[3] 四位的异或
module lfsr8 (
    input  logic       clk,
    input  logic       rst,
    output logic [7:0] q
);
    always_ff @(posedge clk) begin
        if (rst) q <= 8'h01;             // 只要不是全 0 就行：全 0 的异或还是 0，永远出不来
        else     q <= {q[6:0], q[7] ^ q[5] ^ q[4] ^ q[3]};
    end
endmodule
