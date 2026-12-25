// 参考答案：一层压缩，一个加法器
module add3 (
    input  logic [7:0] x, y, z,
    output logic [9:0] sum
);
    logic [7:0] s, c;
    csa #(.N(8)) row (.x(x), .y(y), .z(z), .s(s), .c(c));
    assign sum = {2'b00, s} + {1'b0, c, 1'b0};      // 末尾补一个 0，就是乘 2
endmodule
