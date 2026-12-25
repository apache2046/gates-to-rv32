// 256 × 8 的表，地址一变数据就变（异步读）。
module rom_comb #(
    parameter int DEPTH = 256
) (
    input  logic [$clog2(DEPTH)-1:0] a,
    output logic [7:0]               d
);
    logic [7:0] rom [DEPTH];
    initial for (int i = 0; i < DEPTH; i++) rom[i] = 8'((i*i*i*7 + i*29 + 99) >> 3);   // 没有规律的一张表
    assign d = rom[a];
endmodule
