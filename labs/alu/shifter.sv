// 32 位桶形移位器：五层二选一，第 k 层决定要不要再挪 2^k 位。左移、逻辑右移、算术右移共用这一套
module shifter (
    input  logic [31:0] d,
    input  logic [4:0]  shamt,
    input  logic        left,       // 1 左移，0 右移
    input  logic        arith,      // 右移时：1 补符号位，0 补 0
    output logic [31:0] y
);
    // 把 32 位的次序颠倒过来。只是重新接线，不用门
    function automatic logic [31:0] reverse(input logic [31:0] v);
        for (int i = 0; i < 32; i++) reverse[i] = v[31 - i];
    endfunction

    logic        fill;                              // 从高位那一头补进来的值
    logic [31:0] s0, s1, s2, s3, s4, s5;

    assign fill = arith & ~left & d[31];
    assign s0 = left ? reverse(d) : d;              // 左移：先颠倒，当作右移来做
    assign s1 = shamt[0] ? {{ 1{fill}}, s0[31: 1]} : s0;
    assign s2 = shamt[1] ? {{ 2{fill}}, s1[31: 2]} : s1;
    assign s3 = shamt[2] ? {{ 4{fill}}, s2[31: 4]} : s2;
    assign s4 = shamt[3] ? {{ 8{fill}}, s3[31: 8]} : s3;
    assign s5 = shamt[4] ? {{16{fill}}, s4[31:16]} : s4;
    assign y  = left ? reverse(s5) : s5;            // 再颠倒回来
endmodule
