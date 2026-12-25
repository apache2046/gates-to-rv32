// 摄氏换华氏：y = c × 1.8 + 32。输入输出都以 1/16 度为一格。
// 1.8 存成带 F 位小数的定点数，存得有多准由 F 决定
module c2f #(
    parameter int F = 8
) (
    input  logic signed [11:0] c,           // 传感器读数，−128 – 127.9375 度
    output logic signed [13:0] y
);
    localparam int                K    = (18 * 2**F + 5) / 10;      // 1.8 × 2^F，四舍五入
    localparam logic signed [F+1:0] K_Q  = (F+2)'(K);
    localparam logic signed [F+14:0] HALF = (F+15)'(1) << (F-1);

    logic signed [F+14:0] prod;             // 小数位数：4 + F
    assign prod = c * K_Q + HALF;           // 先加半格再截断，就是四舍五入
    assign y    = 14'(prod >>> F) + 14'sd512;       // 32 度 = 512 格
endmodule
