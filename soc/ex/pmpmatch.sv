// 练习 pmpmatch：PMP 的匹配电路。来了一次访问，逐条规则比较，答复许不许。纯组合逻辑，没有时钟。
//   cfg[i]   就是手册里的 pmpcfg：第 7 位 L（这条规则对 M 态也算数），第 4:3 位 A（怎样匹配），第 2、1、0 位 X、W、R
//   addr[i]  就是手册里的 pmpaddr：物理地址的第 33 到 2 位。所以比较之前，字节地址要先去掉最低两位
// 现在只认得 NA4（正好 4 个字节），许可也没有查。四处 TODO。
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
    logic [N-1:0] hit;                          // 第 i 条规则管得着这个地址
    logic [N-1:0] allow;                        // 归第 i 条规则管的话，许不许

    for (genvar i = 0; i < N; i++) begin : rule
        // TODO 1：TOR，  addr[i-1] ≤ word < addr[i]，第 0 条的下界是 0
        // TODO 2：NAPOT，addr[i] 最低的一串 1 和它们上面的那个 0，这几位不比较，其余的位要相等
        assign hit[i] = cfg[i][4:3] == NA4 && word == addr[i];
        // TODO 3：U 态看 R、W、X；M 态只有 L = 1 的规则才管得着
        assign allow[i] = 1'b1;
    end

    // TODO 4：编号最小的那条匹配的规则说了算；一条也不匹配，M 态放行，U 态拒绝
    assign ok = m_mode || (hit & allow) != '0;
endmodule
