// 练习 5.2：8 位线性反馈移位寄存器（LFSR），一种极省硬件的伪随机数发生器。
// 每拍：整体左移一位，移进来的新最低位是 q[7] ^ q[5] ^ q[4] ^ q[3]。
// 复位值是 8'h01。全 0 是它唯一到不了、也出不来的状态。
module lfsr8 (
    input  logic       clk,
    input  logic       rst,
    output logic [7:0] q
);
    always_ff @(posedge clk) begin
        if (rst) q <= 8'h01;
        else     q <= q;            // TODO：左移并补上反馈位
    end
endmodule
