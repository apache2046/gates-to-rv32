// 四级流水，每一级各等各的（stage.sv）。need[k] 是一件东西在第 k 级要做几个周期，跟着它一起走。
module pipe_go #(
    parameter int W = 8
) (
    input  logic              clk,
    input  logic              rst,
    input  logic              in_valid,
    output logic              in_ready,
    input  logic [W-1:0]      in_data,
    input  logic [3:0][2:0]   in_need,
    output logic              out_valid,        // 这个周期有一件东西走出最后一级
    output logic [W-1:0]      out_data,
    output logic [3:0]        busy,             // 哪几级里有东西（画时空图用）
    output logic [3:0][W-1:0] what
);
    logic go0, go1, go2, ready1, ready2, ready3;
    // 随身带着后面几级要用的 need，用掉一个少一个
    logic [W+8:0] d0;
    logic [W+5:0] d1;
    logic [W+2:0] d2;

    stage #(.W(W + 9)) s0 (.clk, .rst, .in_go(in_valid && in_ready), .in_data({in_data, in_need[3:1]}), .in_need(in_need[0]),
                           .ready(in_ready), .next_ready(ready1), .go(go0), .valid(busy[0]), .data(d0));
    stage #(.W(W + 6)) s1 (.clk, .rst, .in_go(go0), .in_data({d0[W+8:9], d0[8:3]}), .in_need(d0[2:0]),
                           .ready(ready1), .next_ready(ready2), .go(go1), .valid(busy[1]), .data(d1));
    stage #(.W(W + 3)) s2 (.clk, .rst, .in_go(go1), .in_data({d1[W+5:6], d1[5:3]}), .in_need(d1[2:0]),
                           .ready(ready2), .next_ready(ready3), .go(go2), .valid(busy[2]), .data(d2));
    stage #(.W(W))     s3 (.clk, .rst, .in_go(go2), .in_data(d2[W+2:3]), .in_need(d2[2:0]),
                           .ready(ready3), .next_ready(1'b1), .go(out_valid), .valid(busy[3]), .data(out_data));

    assign what = {out_data, d2[W+2:3], d1[W+5:6], d0[W+8:9]};
endmodule
