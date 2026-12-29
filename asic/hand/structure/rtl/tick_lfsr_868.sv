// 每 868 个周期 tick 一次：10 位的移位寄存器，走到 0111001010 时跳一步。由 lfsr.py 生成
module tick (
    input  logic clk,
    input  logic rst,
    output logic tick
);
    logic [9:0] q, d;
    // 圈上只有一个状态在这 8 位上是这个样子，别的位不用看
    assign tick = {q[7], q[6], q[5], q[4], q[3], q[2], q[1], q[0]} == 8'b11001010;
    always_comb begin
        d = {q[8:0], q[9] ^ q[6]};
        d[4] = d[4] ^ tick;                       // 跳过 155 个状态
    end
    always_ff @(posedge clk) q <= rst ? 10'b1110000101 : d;
endmodule
