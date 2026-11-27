// 练习 2.1：把 12 位有符号立即数扩展成 32 位（RV32I 的 I 型立即数就是这么来的）。
// 现在的写法是零扩展，遇到负数会出错。改成符号扩展，然后运行 make sim-sext12
module sext12 (
    input  logic [11:0] imm,
    output logic [31:0] y
);
    assign y = {20'b0, imm};    // TODO：高 20 位应该是什么？
endmodule
