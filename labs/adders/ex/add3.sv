// 练习：三个 8 位数相加，全文只许出现一个 +
//   先用一层 csa（端口 x、y、z、s、c，见 csa.sv）把三个数压成两个，再用一次加法。
//   想清楚两件事：c 要乘 2 再加；和最大是 255 × 3 = 765，sum 是 10 位。
module add3 (
    input  logic [7:0] x, y, z,
    output logic [9:0] sum
);
    // 现在漏掉了 z
    assign sum = {2'b00, x} + {2'b00, y};
endmodule
