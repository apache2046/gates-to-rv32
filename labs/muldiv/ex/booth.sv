// 练习：Booth 编码的有符号乘法器。压缩树和最后的加法已经接好，缺两处：
//   ① booth_enc：由乘数的三位得到这一行要 a 的几倍
//   ② 部分积：照编码的结果取 0、1、2 倍，需要时取负
// 不许用乘号
module booth_enc (
    input  logic [2:0] t,           // 乘数里相邻的三位，和右边一组重叠一位
    output logic       one,         // 这一行要 1 倍
    output logic       two,         // 这一行要 2 倍
    output logic       neg          // 取负
);
    // ① 现在只认得 001 和 010。照正文的编码表补全
    assign one = (t == 3'b001) || (t == 3'b010);
    assign two = 1'b0;
    assign neg = 1'b0;
endmodule

module booth #(
    parameter int N = 8             // 偶数
) (
    input  logic [N-1:0]   a, b,    // 有符号数
    output logic [2*N-1:0] p
);
    localparam int R = N / 2;
    localparam int W = 2 * N;

    logic [N:0]        bx;
    logic [W-1:0]      ax, s, c;
    logic [R:0][W-1:0] row;         // R 行部分积，再加一行：取负是“取反加一”，那些 1 放在这一行

    assign bx = {b, 1'b0};                  // 最右边补一个 0，第一组才凑得满三位
    assign ax = {{N{a[N-1]}}, a};           // 符号扩展到积的宽度

    for (genvar i = 0; i < R; i++) begin : g
        logic         one, two, neg;
        logic [W-1:0] m;
        booth_enc u_enc (.t(bx[2*i+2:2*i]), .one(one), .two(two), .neg(neg));
        // ② m 只会取 0 倍和 1 倍，也不会取负。注意第 i 行的分量是 4 的 i 次方
        assign m                = one ? ax : '0;
        assign row[i]           = m << (2 * i);
        assign row[R][2*i +: 2] = 2'b00;
    end
    assign row[R][W-1:N] = '0;

    csa_tree #(.R(R + 1), .W(W)) u_tree (.rows(row), .s(s), .c(c));
    assign p = s + c;
endmodule
