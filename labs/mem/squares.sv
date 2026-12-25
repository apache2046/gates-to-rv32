// 平方表：给出 x，下一个周期得到 x 的平方。表的内容由 initial 里的循环算出来，不用另外准备文件
module squares (
    input  logic        clk,
    input  logic [7:0]  x,
    output logic [15:0] y
);
    logic [15:0] rom [256];

    initial begin
        for (int i = 0; i < 256; i++) rom[i] = 16'(i * i);
    end

    always_ff @(posedge clk) y <= rom[x];
endmodule
