// 平方表，给出 x，下一个周期得到 x 的平方
module squares (
    input  logic        clk,
    input  logic [7:0]  x,
    output logic [15:0] y
);
    logic [15:0] rom [256];

    initial begin
        for (int i = 0; i < 256; i++) rom[i] = 16'(8'(i) * 8'(i) & 8'hFF);
    end

    always_ff @(posedge clk) y <= rom[x];
endmodule
