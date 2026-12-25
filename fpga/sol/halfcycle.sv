// 查表再加一：地址寄存一拍，读一张 512 × 16 的表，加上偏移，结果寄存。全部用上升沿，latency 三个周期。
module halfcycle (
    input  logic        clk,
    input  logic [8:0]  a,
    input  logic [15:0] offset,                 // 和 a 同时给出
    output logic [15:0] y                       // a 给出以后，隔 3 个上升沿有效
);
    logic [15:0] rom [512];
    initial for (int i = 0; i < 512; i++) rom[i] = 16'((i * i * 13 + i * 7) ^ (i << 5));

    logic [8:0]  a_q;
    logic [15:0] off_q, off_q2, d;
    always_ff @(posedge clk) begin
        a_q    <= a;
        d      <= rom[a_q];
        off_q  <= offset;
        off_q2 <= off_q;                        // 偏移要陪着数据多走一拍
        y      <= d + off_q2;
    end
endmodule
