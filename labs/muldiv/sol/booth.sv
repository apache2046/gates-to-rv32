// 参考答案：Booth 编码的有符号乘法器。每次看乘数的三位，行数减半
module booth_enc (
    input  logic [2:0] t,           // 乘数里相邻的三位，和右边一组重叠一位
    output logic       one,         // 这一行要 1 倍
    output logic       two,         // 这一行要 2 倍
    output logic       neg          // 取负
);
    assign one = t[1] ^ t[0];
    assign two = (t == 3'b011) || (t == 3'b100);
    assign neg = t[2] && (t != 3'b111);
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
    logic [R:0][W-1:0] row;         // R 行部分积，再加一行放“取反加一”的那些 1

    assign bx = {b, 1'b0};                  // 最右边补一个 0，第一组才凑得满三位
    assign ax = {{N{a[N-1]}}, a};           // 符号扩展到积的宽度

    for (genvar i = 0; i < R; i++) begin : g
        logic         one, two, neg;
        logic [W-1:0] m;
        booth_enc u_enc (.t(bx[2*i+2:2*i]), .one(one), .two(two), .neg(neg));
        assign m                = one ? ax : two ? ax << 1 : '0;
        assign row[i]           = (neg ? ~m : m) << (2 * i);
        assign row[R][2*i +: 2] = {1'b0, neg};
    end
    assign row[R][W-1:N] = '0;

    csa_tree #(.R(R + 1), .W(W)) u_tree (.rows(row), .s(s), .c(c));
    assign p = s + c;
endmodule
