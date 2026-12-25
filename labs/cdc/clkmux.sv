// 无毛刺的时钟切换：sel 为 0 时 clk_out 是 clk_a，为 1 时是 clk_b；切换的时候不会冒出窄脉冲。
// 规矩有两条：先把旧的关掉，再把新的打开；开和关都只在那个时钟为低的时候动。
// sel 和两个时钟都没有关系，对面的“我关好了”也来自另一个时钟域，所以各先过一级上升沿触发器再用。
module clkmux (
    input  logic clk_a,
    input  logic clk_b,
    input  logic rst_n,                     // 异步复位：两边都先关着
    input  logic sel,
    output logic clk_out
);
    logic a_want, a_q, a_on;
    logic b_want, b_q, b_on;

    assign a_want = !sel && !b_on;          // 想要 a，而且 b 已经关好了
    assign b_want =  sel && !a_on;

    dffr u_a1 (.clk(clk_a),  .rst_n(rst_n), .d(a_want), .q(a_q));
    dffr u_a2 (.clk(!clk_a), .rst_n(rst_n), .d(a_q),    .q(a_on));      // 下降沿：clk_a 正好变低

    dffr u_b1 (.clk(clk_b),  .rst_n(rst_n), .d(b_want), .q(b_q));
    dffr u_b2 (.clk(!clk_b), .rst_n(rst_n), .d(b_q),    .q(b_on));

    assign clk_out = (clk_a && a_on) || (clk_b && b_on);
endmodule
