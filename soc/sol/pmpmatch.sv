// 练习 pmpmatch 的参考答案
module pmpmatch #(
    parameter int N = 4                         // 几条规则，至少 2
) (
    input  logic [N-1:0][7:0]  cfg,
    input  logic [N-1:0][31:0] addr,
    input  logic [31:0]        a,               // 要访问的字节地址。一次访问不会跨过 4 字节的边界
    input  logic               r, w, x,         // 取数、存数、取指，正好一个是 1
    input  logic               m_mode,          // 1 = M 态，0 = U 态
    output logic               ok
);
    localparam logic [1:0] TOR = 2'd1, NA4 = 2'd2, NAPOT = 2'd3;        // 0 是 OFF：这条规则不用

    wire [31:0] word = {2'b00, a[31:2]};        // 字节地址去掉最低两位
    wire [N-1:0][31:0] low = {addr[N-2:0], 32'd0};      // TOR 的下界：上一条的 addr，第 0 条是 0
    logic [N-1:0] hit;                          // 第 i 条规则管得着这个地址
    logic [N-1:0] allow;                        // 归第 i 条规则管的话，许不许

    for (genvar i = 0; i < N; i++) begin : rule
        wire [31:0] skip = addr[i] ^ (addr[i] + 32'd1);     // 最低的一串 1 和上面的那个 0
        assign hit[i] = cfg[i][4:3] == TOR   ? word >= low[i] && word < addr[i]
                      : cfg[i][4:3] == NA4   ? word == addr[i]
                      : cfg[i][4:3] == NAPOT ? ((word ^ addr[i]) & ~skip) == '0
                      : 1'b0;
        assign allow[i] = (m_mode && !cfg[i][7])
                       || (x && cfg[i][2]) || (w && cfg[i][1]) || (r && cfg[i][0]);
    end

    always_comb begin
        ok = m_mode;                            // 一条也不匹配：M 态放行，U 态拒绝
        for (int i = N - 1; i >= 0; i--)        // 倒着来：编号最小的最后写，它说了算
            if (hit[i])
                ok = allow[i];
    end
endmodule
