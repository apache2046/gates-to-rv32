// 三个状态的小状态机，独热码：平时在 IDLE；go 变成 1 就去 RUN；go 变回 0 就去 BACK，再过一个周期回到 IDLE。
// go 来自别的时钟域，先过同步器再用。
module onehot (
    input  logic       clk,
    input  logic       rst,
    input  logic       go,                  // 什么时候变，和 clk 没有关系
    output logic [2:0] st                   // {BACK, RUN, IDLE}：任何时候都应当恰好有一位是 1
);
    logic       go_s;
    logic [2:0] next;

    sync2 u_sync (.clk(clk), .d(go), .q(go_s));

    assign next[0] = (st[0] && !go_s) || st[2];
    assign next[1] = (st[0] || st[1]) && go_s;
    assign next[2] = st[1] && !go_s;

    dffm #(.INIT(1'b1)) u0 (.clk(clk), .rst(rst), .d(next[0]), .q(st[0]));
    dffm #(.INIT(1'b0)) u1 (.clk(clk), .rst(rst), .d(next[1]), .q(st[1]));
    dffm #(.INIT(1'b0)) u2 (.clk(clk), .rst(rst), .d(next[2]), .q(st[2]));
endmodule
