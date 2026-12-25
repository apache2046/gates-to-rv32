// 练习 shift4：四合一的移位器
//   mode  00 左移      01 逻辑右移
//         10 算术右移  11 循环右移：从低位那头掉出去的，依次从高位那头补回来
// 功能对了以后还要数查找表：只准有一套五层的选择器，超过 350 个就不通过
module shift4 (
    input  logic [31:0] d,
    input  logic [4:0]  shamt,
    input  logic [1:0]  mode,
    output logic [31:0] y
);
    // 下面只会逻辑右移。可以从 ../shifter.sv 抄起，再想想循环右移每一层该补什么
    logic [31:0] s1, s2, s3, s4;
    assign s1 = shamt[0] ? { 1'b0,  d[31: 1]} : d;
    assign s2 = shamt[1] ? { 2'b0, s1[31: 2]} : s1;
    assign s3 = shamt[2] ? { 4'b0, s2[31: 4]} : s2;
    assign s4 = shamt[3] ? { 8'b0, s3[31: 8]} : s3;
    assign y  = shamt[4] ? {16'b0, s4[31:16]} : s4;

    logic unused;
    assign unused = &{1'b0, mode};      // 用上 mode 以后，把这两行删掉
endmodule
