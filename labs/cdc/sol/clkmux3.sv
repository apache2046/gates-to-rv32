// 练习 clkmux3 的参考答案：每个时钟一条“先过同步器、再在下降沿开关”的支路，要等另外两个都关好才打开自己。
module clkmux3 (
    input  logic [2:0] clk_in,
    input  logic       rst_n,
    input  logic [2:0] want,
    output logic       clk_out
);
    logic [2:0] go, q, on;

    for (genvar i = 0; i < 3; i++) begin : g
        assign go[i] = want[i] && !on[(i + 1) % 3] && !on[(i + 2) % 3];
        dffr u1 (.clk(clk_in[i]),  .rst_n(rst_n), .d(go[i]), .q(q[i]));
        dffr u2 (.clk(!clk_in[i]), .rst_n(rst_n), .d(q[i]),  .q(on[i]));
    end

    assign clk_out = |(clk_in & on);
endmodule
