// 同样两段流水，把中间那级寄存器往前挪了一轮：第一段比两轮，第二段比一轮。latency 没有变
module max8 (
    input  logic        clk,
    input  logic [63:0] x,
    output logic [7:0]  y
);
    logic [63:0] q;
    logic [31:0] r1;
    logic [15:0] r2, r2_q;
    logic [7:0]  best;
    always_ff @(posedge clk) q <= x;

    for (genvar i = 0; i < 4; i++) begin : g_r1
        max2 u (.a(q[16*i +: 8]), .b(q[16*i+8 +: 8]), .y(r1[8*i +: 8]));
    end
    for (genvar i = 0; i < 2; i++) begin : g_r2
        max2 u (.a(r1[16*i +: 8]), .b(r1[16*i+8 +: 8]), .y(r2[8*i +: 8]));
    end
    always_ff @(posedge clk) r2_q <= r2;
    max2 u_r3 (.a(r2_q[7:0]), .b(r2_q[15:8]), .y(best));

    always_ff @(posedge clk) y <= best;
endmodule
