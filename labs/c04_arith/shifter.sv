// 32 位桶形移位器：5 层二选一，第 k 层决定“要不要再移 2^k 位”。
//   left = 1：左移，低位补 0
//   left = 0：右移；arith = 1 时高位补符号位，否则补 0
module shifter (
    input  logic [31:0] d,
    input  logic [4:0]  shamt,
    input  logic        left,
    input  logic        arith,
    output logic [31:0] y
);
    // 左移 = 把位序颠倒 → 右移 → 再颠倒回来，这样只需要一套右移的选择器
    function automatic logic [31:0] reverse(input logic [31:0] v);
        for (int i = 0; i < 32; i++) reverse[i] = v[31 - i];
    endfunction

    logic        fill;                      // 右移时从高位补进来的那一位
    logic [31:0] s0, s1, s2, s3, s4, s5;

    assign fill = arith & ~left & d[31];
    assign s0 = left ? reverse(d) : d;
    assign s1 = shamt[0] ? {{ 1{fill}}, s0[31: 1]} : s0;     // 移 1 位
    assign s2 = shamt[1] ? {{ 2{fill}}, s1[31: 2]} : s1;     // 移 2 位
    assign s3 = shamt[2] ? {{ 4{fill}}, s2[31: 4]} : s2;     // 移 4 位
    assign s4 = shamt[3] ? {{ 8{fill}}, s3[31: 8]} : s3;     // 移 8 位
    assign s5 = shamt[4] ? {{16{fill}}, s4[31:16]} : s4;     // 移 16 位
    assign y  = left ? reverse(s5) : s5;
endmodule
