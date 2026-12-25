// 移位器的另一种写法：漏斗。把 63 位宽的一条送进来，每次只留 32 位的一个窗口
//   右移：{要补的 31 位, d}，窗口往高处挪 shamt 位
//   左移：{d, 31 个 0}，窗口往高处挪 31 - shamt 位，也就是 ~shamt
module shifter (
    input  logic [31:0] d,
    input  logic [4:0]  shamt,
    input  logic        left,
    input  logic        arith,
    output logic [31:0] y
);
    logic [62:0] w0;
    logic [46:0] w1;                            // 每过一层，用不到的高位就少一截
    logic [38:0] w2;
    logic [34:0] w3;
    logic [32:0] w4;
    logic [4:0]  n;

    assign w0 = left ? {d, 31'b0} : {{31{arith & d[31]}}, d};
    assign n  = left ? ~shamt : shamt;
    assign w1 = n[4] ? w0[62:16] : w0[46:0];
    assign w2 = n[3] ? w1[46: 8] : w1[38:0];
    assign w3 = n[2] ? w2[38: 4] : w2[34:0];
    assign w4 = n[1] ? w3[34: 2] : w3[32:0];
    assign y  = n[0] ? w4[32: 1] : w4[31:0];
endmodule
