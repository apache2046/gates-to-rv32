// 查表再加一：地址寄存一拍，读一张 512 × 16 的表，加上偏移，结果寄存。表在下降沿读，所以 latency 只有两个周期。
// 功能是对的，可是从下降沿到上升沿只有半个周期。改成全部用上升沿，latency 放宽到三个周期
module halfcycle (
    input  logic        clk,
    input  logic [8:0]  a,
    input  logic [15:0] offset,                 // 和 a 同时给出
    output logic [15:0] y                       // a 给出以后，隔 3 个上升沿有效（骨架里是 2 个，也接受）
);
    logic [15:0] rom [512];
    initial for (int i = 0; i < 512; i++) rom[i] = 16'((i * i * 13 + i * 7) ^ (i << 5));

    logic [8:0]  a_q;
    logic [15:0] off_q, d;
    always_ff @(posedge clk) begin
        a_q   <= a;
        off_q <= offset;
        y     <= d + off_q;
    end
    always_ff @(negedge clk) d <= rom[a_q];
endmodule
