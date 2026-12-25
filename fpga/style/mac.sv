// 乘完累加：滤波器、矩阵乘法里到处都是它。
module mac (
    input  logic        clk,
    input  logic        rst,
    input  logic [15:0] a,
    input  logic [15:0] b,
    output logic [31:0] y
);
    always_ff @(posedge clk)
        if (rst) y <= 32'd0;
        else     y <= y + a * b;
endmodule
