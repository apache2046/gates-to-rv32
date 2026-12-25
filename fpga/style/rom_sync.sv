// 同一张表，改成同步读：下个周期才给数据。
module rom_sync #(
    parameter int DEPTH = 256
) (
    input  logic                     clk,
    input  logic [$clog2(DEPTH)-1:0] a,
    output logic [7:0]               d
);
    logic [7:0] rom [DEPTH];
    initial for (int i = 0; i < DEPTH; i++) rom[i] = 8'((i*i*i*7 + i*29 + 99) >> 3);   // 没有规律的一张表
    always_ff @(posedge clk) d <= rom[a];
endmodule
