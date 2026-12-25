// 项目 1 的参考设计：算 → 变成十进制 → 排版 → 点亮。这一层只有接线
module calc (
    input  logic [7:0]      a, b,
    input  logic [1:0]      op,
    output logic [3:0][6:0] seg
);
    logic [15:0]     mag;               // 结果的绝对值
    logic            neg, div0;
    logic [4:0][3:0] bcd;               // 五位十进制，bcd[0] 是个位
    logic [3:0][3:0] code;              // 四个位置各显示什么

    arith   u_arith   (.a(a), .b(b), .op(op), .mag(mag), .neg(neg), .div0(div0));
    bin2bcd u_bin2bcd (.bin(mag), .bcd(bcd));
    layout  u_layout  (.bcd(bcd), .neg(neg), .div0(div0), .code(code));

    for (genvar i = 0; i < 4; i++) begin : g_digit
        seg7 u_seg7 (.code(code[i]), .seg(seg[i]));
    end
endmodule
