// 从一块芯片的位流里读回来的网表：四只触发器，四张查找表。它是什么电路？
// SB_LUT4：O 等于 LUT_INIT 的第 {I3, I2, I1, I0} 位。SB_DFFSR：上升沿存 D，R = 1 时存 0。
module mystery_net (input clk, input rst, output [3:0] q);
    wire [3:0] d;
    SB_LUT4 #(.LUT_INIT(16'h3cc3)) l0 (.O(d[0]), .I0(q[0]), .I1(q[1]), .I2(q[2]), .I3(q[3]));
    SB_LUT4 #(.LUT_INIT(16'he44e)) l1 (.O(d[1]), .I0(q[0]), .I1(q[1]), .I2(q[2]), .I3(q[3]));
    SB_LUT4 #(.LUT_INIT(16'hb0f4)) l2 (.O(d[2]), .I0(q[0]), .I1(q[1]), .I2(q[2]), .I3(q[3]));
    SB_LUT4 #(.LUT_INIT(16'hfe10)) l3 (.O(d[3]), .I0(q[0]), .I1(q[1]), .I2(q[2]), .I3(q[3]));
    SB_DFFSR f0 (.Q(q[0]), .C(clk), .D(d[0]), .R(rst));
    SB_DFFSR f1 (.Q(q[1]), .C(clk), .D(d[1]), .R(rst));
    SB_DFFSR f2 (.Q(q[2]), .C(clk), .D(d[2]), .R(rst));
    SB_DFFSR f3 (.Q(q[3]), .C(clk), .D(d[3]), .R(rst));
endmodule
