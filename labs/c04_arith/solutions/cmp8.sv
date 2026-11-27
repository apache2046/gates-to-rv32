// 练习 4.1 参考答案
module cmp8 (
    input  logic [7:0] a,
    input  logic [7:0] b,
    output logic       eq,
    output logic       ltu,
    output logic       lt
);
    logic [8:0] diff;
    assign diff = {1'b0, a} + {1'b0, ~b} + 9'd1;

    assign eq  = (diff[7:0] == 8'd0);
    assign ltu = ~diff[8];
    // 符号相同：减法不会溢出，差的符号位就是答案。符号不同：负的那个小。
    assign lt  = (a[7] == b[7]) ? diff[7] : a[7];
endmodule
