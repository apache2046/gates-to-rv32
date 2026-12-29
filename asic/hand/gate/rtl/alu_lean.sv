// 手工 ALU 的想法，写成普通的 RTL：没有点名任何单元，端口和功能与 cpu/common/alu.sv 一样，可以直接顶替它。
//
// 分成三个模块，综合的时候一块一块地交给 ABC（见 rival.py 的 blocks）：译码 alu_ctl、移位器 lean_shift、加法器和其余 lean_arith。
// 顶层只有连线，一个门也不要留在那里。并成一整块，ABC 以为所有输入同时到，会在译码上白花力气；分开以后，每一块还可以用自己合适的配方。

/* verilator lint_off DECLFILENAME */

// 一个右移器，左移靠首尾颠倒。每一级都是反相的二选一 ~((d0 | s) & (d1 | sn))。
// 平时 s 和 sn 一正一反；两根都是 1，输出就是 0，整个移位器闭嘴
module lean_shift (
    input  logic [31:0] a,
    input  logic [4:0]  s, sn,          // 移 1、2、4、8、16 位
    input  logic        l, r,           // 首尾两次颠倒
    input  logic        arith,          // 算术右移：左边补符号位，不补 0
    output logic [31:0] y_n             // 低有效
);
    logic [31:0] v [0:6];               // v[0] 颠倒过一次，低有效；以后每移一级，极性翻一次
    wire         fill = arith && a[31];
    genvar i, k;
    generate
        for (i = 0; i < 32; i = i + 1) begin : g_ends
            assign v[0][i] = ~((a[i] | l) & (a[31 - i] | r));
            assign y_n[i]  = ~((v[5][i] | l) & (v[5][31 - i] | r));
        end
        for (k = 0; k < 5; k = k + 1) begin : g_stage
            localparam int D = 1 << k;
            wire f = k % 2 == 0 ? !fill : fill;
            for (i = 0; i < 32; i = i + 1) begin : g_bit
                if (i + D < 32) begin : g_in
                    assign v[k + 1][i] = ~((v[k][i] | s[k]) & (v[k][i + D] | sn[k]));
                end else begin : g_fill
                    assign v[k + 1][i] = ~((v[k][i] | s[k]) & (f | sn[k]));
                end
            end
        end
    endgenerate
    assign v[6] = '0;                   // 没有用到，只是让下标整齐
endmodule

// 一个加法器做加、减、比较、与、或、异或：只要管住产生 g、传播 p 和半和 h，进位全 0 或者全 1，和就是逻辑运算的结果
module lean_arith #(
    parameter int TREE = 0              // 进位树：0 Sklansky，1 Kogge-Stone，2 Brent-Kung
) (
    input  logic [31:0] a, b,
    input  logic        sub, x, z1, z2, cin_n, en, sgn, slt,
    input  logic [31:0] sh_n,           // 移位器的结果，低有效
    output logic [31:0] y
);
    wire [31:0] bb = b ^ {32{sub}};
    wire [31:0] g  = a & bb & {32{x}};                  // x = 0：不许产生，进位全 0
    wire [31:0] p  = a | bb | {32{z1}};                 // z1 = 1：每一位都传播，进位全 1
    wire [31:0] h  = (a | bb | {32{z2}}) & ~g;          // 半和借用产生的那只与非门；z2 = 1 时变成 !(a·b)

    // 进位树：gg[n][i] 是第 n 层以后，第 i 位往右一段的产生
    localparam int LAYERS = TREE == 2 ? 9 : 5;
    logic [31:0] gg [0:LAYERS], pp [0:LAYERS];
    assign gg[0] = {g[31:1], g[0] | (p[0] & !cin_n)};    // 最低位的进位并进第 0 位
    assign pp[0] = p;
    genvar i, n;
    generate
        for (n = 0; n < LAYERS; n = n + 1) begin : g_layer
            for (i = 0; i < 32; i = i + 1) begin : g_bit
                // 这一层里，第 i 位要和右边哪一位合并；-1 表示不动
                localparam int UP = 1 << n;                             // Brent-Kung 上半截：每隔 2 的 n+1 次方位合并一次
                localparam int DN = n < 5 ? 1 : 1 << (8 - n);           // 下半截：把中间的位补齐
                localparam int J = TREE == 0 ? (((i >> n) % 2 == 1) ? ((i >> n) << n) - 1 : -1)
                                 : TREE == 1 ? i - (1 << n)
                                 : n < 5     ? (((i + 1) % (2 * UP) == 0) ? i - UP : -1)
                                 :             (((i + 1) % (2 * DN) == DN && i >= 2 * DN) ? i - DN : -1);
                if (J >= 0) begin : g_merge
                    assign gg[n + 1][i] = gg[n][i] | (pp[n][i] & gg[n][J]);
                    assign pp[n + 1][i] = pp[n][i] & pp[n][J];
                end else begin : g_keep
                    assign gg[n + 1][i] = gg[n][i];
                    assign pp[n + 1][i] = pp[n][i];
                end
            end
        end
    endgenerate

    wire [31:0] sum_n = ~(h ^ {gg[LAYERS][30:0], !cin_n});
    wire        lt    = !gg[LAYERS][31] ^ (sgn && !h[31]);               // a - b 没有进位就是小于；有符号时再看两个符号位
    wire [31:0] res_n = (sum_n & {32{en}}) | sh_n;
    assign y = {~res_n[31:1], ~(res_n[0] & !(lt && slt))};
endmodule

module alu #(
    parameter int TREE = 0
) (
    input  logic [31:0] a, b,
    input  alu_pkg::alu_op_t op,
    output logic [31:0] y
);
    logic sub, x, z1, z2, cin_n, en, sgn, slt, l, r;
    logic [4:0] s, sn;
    logic [31:0] sh_n;
    alu_ctl    u_ctl (.op(op), .sh(b[4:0]), .sub(sub), .x(x), .z1(z1), .z2(z2), .cin_n(cin_n), .en(en), .sgn(sgn), .slt(slt), .l(l), .r(r), .s(s), .sn(sn));
    lean_shift u_sh  (.a(a), .s(s), .sn(sn), .l(l), .r(r), .arith(op[3]), .y_n(sh_n));
    lean_arith #(.TREE(TREE)) u_ar (.a(a), .b(b), .sub(sub), .x(x), .z1(z1), .z2(z2), .cin_n(cin_n), .en(en), .sgn(sgn), .slt(slt), .sh_n(sh_n), .y(y));
endmodule
