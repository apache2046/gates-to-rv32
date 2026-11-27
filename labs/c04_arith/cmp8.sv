// 练习 4.1：8 位比较器。只用一次减法，给出三个结果：
//   eq  ：a 等于 b
//   ltu ：把 a、b 当无符号数，a < b
//   lt  ：把 a、b 当有符号数，a < b
// eq 和 ltu 已经写好。lt 现在直接抄了 ltu，符号不同的时候会出错。
module cmp8 (
    input  logic [7:0] a,
    input  logic [7:0] b,
    output logic       eq,
    output logic       ltu,
    output logic       lt
);
    logic [8:0] diff;                       // a - b，多留一位看借位
    assign diff = {1'b0, a} + {1'b0, ~b} + 9'd1;

    assign eq  = (diff[7:0] == 8'd0);
    assign ltu = ~diff[8];
    assign lt  = ltu;                       // TODO：改成有符号比较
endmodule
