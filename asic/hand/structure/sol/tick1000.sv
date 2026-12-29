// 每 1000 个周期，tick 响一个周期。10 位的移位寄存器，一圈本来有 1023 个状态，
// 走到 0000111000 时跳过 23 个
module tick (
    input  logic clk,
    input  logic rst,
    output logic tick
);
    logic [9:0] q, d;
    // 圈上只有一个状态在这 9 位上是这个样子，别的位不用看
    assign tick = q[8:0] == 9'b000111000;
    always_comb begin
        d = {q[8:0], q[9] ^ q[2]};
        d[0] = d[0] ^ tick;                       // 跳过 23 个状态
    end
    always_ff @(posedge clk) q <= rst ? 10'b0001110001 : d;
endmodule
