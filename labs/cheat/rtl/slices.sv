// 拼接、复制、切片、扩展：除了最后一行，都只是把线换个接法
module slices (
    input  logic [7:0]  a,
    input  logic [3:0]  n,
    input  logic [31:0] w,
    input  logic [2:0]  i,
    output logic [15:0] cat,
    output logic [15:0] rep,
    output logic [3:0]  hi,
    output logic [7:0]  sext,
    output logic [7:0]  zext,
    output logic [31:0] swap,
    output logic [3:0]  nib
);
    assign cat  = {a, 8'h5A};                   // 拼接：先写的在高位
    assign rep  = {4{n}};                       // 复制 4 次
    assign hi   = a[7:4];                       // 固定的一段：[高位:低位]
    assign sext = {{4{n[3]}}, n};               // 符号扩展：把符号位复制到高位
    assign zext = {4'b0, n};                    // 零扩展
    assign swap = {w[7:0], w[15:8], w[23:16], w[31:24]};     // 字节序翻转
    assign nib  = w[4*i +: 4];                  // 从第 4*i 位起取 4 位，起点是变量
endmodule
