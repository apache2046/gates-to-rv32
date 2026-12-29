// 256 行的表：让工具自己去找规律。
module bcd8 (
    input  logic [7:0] x,
    output logic [1:0] h,
    output logic [3:0] t,
    output logic [3:0] o
);
    logic [9:0] rom[256];
    always_comb
        for (int i = 0; i < 256; i++) rom[i] = {2'(i / 100), 4'(i / 10 % 10), 4'(i % 10)};
    assign {h, t, o} = rom[x];
endmodule
