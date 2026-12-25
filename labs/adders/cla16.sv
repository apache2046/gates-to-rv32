// 16 位超前进位加法器：同一个 lcu4 用五次，下面四个管四组，上面一个管组和组之间
module cla16 (
    input  logic [15:0] a, b,
    input  logic        cin,
    output logic [15:0] sum,
    output logic        cout
);
    logic [15:0] g, p, c;                   // 每一位：产生、传播、进入这一位的进位
    logic [3:0]  gg, pp, cc;                // 每一组：产生、传播、进入这一组的进位
    logic        g_all, p_all;

    assign g = a & b;
    assign p = a ^ b;

    for (genvar k = 0; k < 4; k++) begin : g_group
        assign c[4*k] = cc[k];
        lcu4 u (.g(g[4*k +: 4]), .p(p[4*k +: 4]), .c0(cc[k]),
                .c(c[4*k+1 +: 3]), .gg(gg[k]), .pp(pp[k]));
    end

    assign cc[0] = cin;
    lcu4 top (.g(gg), .p(pp), .c0(cin), .c(cc[3:1]), .gg(g_all), .pp(p_all));

    assign sum  = p ^ c;
    assign cout = g_all | (p_all & cin);
endmodule
