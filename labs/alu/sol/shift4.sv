// 四合一的移位器：左移、逻辑右移、算术右移、循环右移共用一套五层的选择器
module shift4 (
    input  logic [31:0] d,
    input  logic [4:0]  shamt,
    input  logic [1:0]  mode,
    output logic [31:0] y
);
    function automatic logic [31:0] reverse(input logic [31:0] v);
        for (int i = 0; i < 32; i++) reverse[i] = v[31 - i];
    endfunction

    logic        left, turn, fill;
    logic [31:0] s0, s1, s2, s3, s4, s5;
    assign left = (mode == 2'b00);
    assign turn = (mode == 2'b11);
    assign fill = (mode == 2'b10) && d[31];

    // 每一层：不循环时补 fill，循环时补这一层从低位掉出去的那几位
    assign s0 = left ? reverse(d) : d;
    assign s1 = shamt[0] ? {turn ? s0[0]    : { 1{fill}}, s0[31: 1]} : s0;
    assign s2 = shamt[1] ? {turn ? s1[1:0]  : { 2{fill}}, s1[31: 2]} : s1;
    assign s3 = shamt[2] ? {turn ? s2[3:0]  : { 4{fill}}, s2[31: 4]} : s2;
    assign s4 = shamt[3] ? {turn ? s3[7:0]  : { 8{fill}}, s3[31: 8]} : s3;
    assign s5 = shamt[4] ? {turn ? s4[15:0] : {16{fill}}, s4[31:16]} : s4;
    assign y  = left ? reverse(s5) : s5;
endmodule
