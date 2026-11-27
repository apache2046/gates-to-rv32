// 练习 2.1 参考答案：把符号位 imm[11] 复制 20 份放在高位。
module sext12 (
    input  logic [11:0] imm,
    output logic [31:0] y
);
    assign y = {{20{imm[11]}}, imm};
endmodule
