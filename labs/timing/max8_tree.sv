// 八个 8 位数里最大的一个，像淘汰赛一样两两比：还是七次比较，但任何一个数都只过三级
module max8 (
    input  logic        clk,
    input  logic [63:0] x,
    output logic [7:0]  y
);
    logic [63:0] q;
    logic [31:0] r1;                // 第一轮剩四个
    logic [15:0] r2;                // 第二轮剩两个
    logic [7:0]  best;
    always_ff @(posedge clk) q <= x;

    for (genvar i = 0; i < 4; i++) begin : g_r1
        max2 u (.a(q[16*i +: 8]), .b(q[16*i+8 +: 8]), .y(r1[8*i +: 8]));
    end
    for (genvar i = 0; i < 2; i++) begin : g_r2
        max2 u (.a(r1[16*i +: 8]), .b(r1[16*i+8 +: 8]), .y(r2[8*i +: 8]));
    end
    max2 u_r3 (.a(r2[7:0]), .b(r2[15:8]), .y(best));

    always_ff @(posedge clk) y <= best;
endmodule
