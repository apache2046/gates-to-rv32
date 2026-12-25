// ECP5 两种大件的仿真模型。Yosys 带了小单元的模型（LUT4、TRELLIS_FF……），DP16KD 和 MULT18X18D 却只有一个空壳。
// 只写了这个系统用得到的几种用法；遇到别的用法会停下来说明白，不会悄悄算错。
// 两个端口在同一个沿上一写一读同一个位置时，读口给 x：真的芯片在这种时候不保证给什么。
`timescale 1ns/1ps
`define BUS14(n) n``13, n``12, n``11, n``10, n``9, n``8, n``7, n``6, n``5, n``4, n``3, n``2, n``1, n``0
`define BUS18(n) n``17, n``16, n``15, n``14, `BUS14(n)
`define ROW(h) INITVAL_``h``0 = 0, INITVAL_``h``1 = 0, INITVAL_``h``2 = 0, INITVAL_``h``3 = 0, INITVAL_``h``4 = 0, INITVAL_``h``5 = 0, \
               INITVAL_``h``6 = 0, INITVAL_``h``7 = 0, INITVAL_``h``8 = 0, INITVAL_``h``9 = 0, INITVAL_``h``A = 0, INITVAL_``h``B = 0, \
               INITVAL_``h``C = 0, INITVAL_``h``D = 0, INITVAL_``h``E = 0, INITVAL_``h``F = 0
`define ALL(h) INITVAL_``h``F, INITVAL_``h``E, INITVAL_``h``D, INITVAL_``h``C, INITVAL_``h``B, INITVAL_``h``A, INITVAL_``h``9, INITVAL_``h``8, \
               INITVAL_``h``7, INITVAL_``h``6, INITVAL_``h``5, INITVAL_``h``4, INITVAL_``h``3, INITVAL_``h``2, INITVAL_``h``1, INITVAL_``h``0

module DP16KD #(
    parameter DATA_WIDTH_A = 18, DATA_WIDTH_B = 18, REGMODE_A = "NOREG", REGMODE_B = "NOREG", RESETMODE = "SYNC", ASYNC_RESET_RELEASE = "SYNC",
    parameter CSDECODE_A = "0b000", CSDECODE_B = "0b000", WRITEMODE_A = "NORMAL", WRITEMODE_B = "NORMAL", CLKAMUX = "CLKA", CLKBMUX = "CLKB", GSR = "ENABLED",
    parameter [319:0] `ROW(0), `ROW(1), `ROW(2), `ROW(3)
) (
    input  CLKA, CEA, OCEA, WEA, RSTA, CSA0, CSA1, CSA2, `BUS14(ADA), `BUS18(DIA),
    input  CLKB, CEB, OCEB, WEB, RSTB, CSB0, CSB1, CSB2, `BUS14(ADB), `BUS18(DIB),
    output `BUS18(DOA), `BUS18(DOB)
);
    // 18 kbit = 1024 × 18。1、2、4 位宽的时候用不到每个字节的第 9 位
    logic [17:0] mem [0:1023];
    wire  [64*320-1:0] init = {`ALL(3), `ALL(2), `ALL(1), `ALL(0)};
    wire  [13:0] a = {`BUS14(ADA)}, b = {`BUS14(ADB)};
    wire  [35:0] d = {`BUS18(DIB), `BUS18(DIA)};
    logic [35:0] q = 36'd0;
    logic [17:0] qa = 18'd0;

    task automatic stop(input string what);
        $display("FAIL  DP16KD：模型里没有这种用法：%s（%m）", what);
        $finish;
    endtask

    initial begin
        #0;
        for (int i = 0; i < 1024; i++) mem[i] = init[20*i +: 18];
        if (REGMODE_A != "NOREG" || REGMODE_B != "NOREG")               stop("输出寄存器");
        if (CLKAMUX != "CLKA" || CLKBMUX != "CLKB")                     stop("下降沿");
        if ((DATA_WIDTH_A == 36) != (DATA_WIDTH_B == 36))               stop("一边 36 位，另一边不是");
        if (WRITEMODE_A == "WRITETHROUGH" || WRITEMODE_B == "WRITETHROUGH") stop("写的时候读出新值");
    end
    always @(posedge CLKA) if (CEA && (RSTA || CSA0 || CSA1 || CSA2))   stop("A 口的复位或片选");
    always @(posedge CLKB) if (CEB && (RSTB || CSB0 || CSB1 || CSB2))   stop("B 口的复位或片选");

    // 写口 A：宽度 w 时，地址的低几位选出一个 18 位的字里从哪一位开始
    function automatic int from(input logic [13:0] addr, input int w);
        from = (w >= 18) ? 0 : 9 * addr[3] + (w == 9 ? 0 : (addr[2:0] & ~(w - 1)));
    endfunction
    always @(posedge CLKA)
        if (CEA && WEA) begin
            if (DATA_WIDTH_A == 36) begin
                for (int i = 0; i < 4; i++) if (a[i]) mem[{a[13:5], i[1]}][9*i[0] +: 9] <= d[9*i +: 9];
            end else if (DATA_WIDTH_A == 18) begin
                for (int i = 0; i < 2; i++) if (a[i]) mem[a[13:4]][9*i +: 9] <= d[9*i +: 9];
            end else begin
                for (int i = 0; i < DATA_WIDTH_A; i++) mem[a[13:4]][from(a, DATA_WIDTH_A) + i] <= d[i];
            end
        end

    // 读口 A：只读的存储器用的就是它，这时 B 口关着。写的那个沿上，读出旧值（READBEFOREWRITE）或者不动（NORMAL）
    always @(posedge CLKA)
        if (CEA && DATA_WIDTH_A != 36 && (!WEA || WRITEMODE_A == "READBEFOREWRITE")) qa <= mem[a[13:4]] >> from(a, DATA_WIDTH_A);

    // 读口 B。hit：A 正在写同一个位置
    wire hit = CEA && WEA
        && (DATA_WIDTH_A == 36 ? a[13:5] == b[13:5] && a[3:0] != 0
          : DATA_WIDTH_A == 18 ? a[13:4] == b[13:4] && a[1:0] != 0
          : a[13:4] == b[13:4] && from(a, DATA_WIDTH_A) == from(b, DATA_WIDTH_B));
    always @(posedge CLKB)
        if (CEB && WEB)                   stop("从 B 口写");
        else if (CEB) begin
            if (hit)                      q <= 'x;
            else if (DATA_WIDTH_B == 36)  q <= {mem[{b[13:5], 1'b1}], mem[{b[13:5], 1'b0}]};
            else                          q <= {mem[b[13:4]] >> from(b, DATA_WIDTH_B), 18'd0};
        end
    assign {`BUS18(DOB)} = q[35:18];
    assign {`BUS18(DOA)} = (DATA_WIDTH_B == 36) ? q[17:0] : qa;
endmodule

// 18 × 18 有符号乘法。只写了不带内部寄存器的用法
module MULT18X18D (
    input  `BUS18(A), `BUS18(B), `BUS18(C), SIGNEDA, SIGNEDB, SOURCEA, SOURCEB,
    output P35, P34, P33, P32, P31, P30, P29, P28, P27, P26, P25, P24, P23, P22, P21, P20, P19, P18, `BUS18(P)
);
    wire signed [18:0] a = {SIGNEDA & A17, `BUS18(A)}, b = {SIGNEDB & B17, `BUS18(B)};
    assign {P35, P34, P33, P32, P31, P30, P29, P28, P27, P26, P25, P24, P23, P22, P21, P20, P19, P18, `BUS18(P)} = 36'(a * b);
endmodule
