// 各等各的，再把第 1 级前面的那一格换成 4 格的队列：第 0 级做完就能走，不必等第 1 级腾出位置。
// 队头的那件东西就算在第 1 级里：它的 need[1] 从排到队头开始数。
module pipe_queue #(
    parameter int W = 8
) (
    input  logic              clk,
    input  logic              rst,
    input  logic              in_valid,
    output logic              in_ready,
    input  logic [W-1:0]      in_data,
    input  logic [3:0][2:0]   in_need,
    output logic              out_valid,
    output logic [W-1:0]      out_data,
    output logic [3:0]        busy,
    output logic [3:0][W-1:0] what
);
    logic         go0, go1, go2, ready1, ready2, ready3, done1;
    logic [W+8:0] d0, d1;                       // d1 是队头
    logic [W+2:0] d2;
    logic [2:0]   cnt1;                         // 队头已经做了几个周期

    stage #(.W(W + 9)) s0 (.clk, .rst, .in_go(in_valid && in_ready), .in_data({in_data, in_need[3:1]}), .in_need(in_need[0]),
                           .ready(in_ready), .next_ready(ready1), .go(go0), .valid(busy[0]), .data(d0));

    fifo #(.WIDTH(W + 9), .DEPTH(4)) q (.clk, .rst, .in_valid(go0), .in_ready(ready1), .in_data(d0),
                                        .out_valid(busy[1]), .out_ready(done1 && ready2), .out_data(d1));
    assign done1 = (cnt1 + 3'd1 == d1[2:0]);
    assign go1   = busy[1] && done1 && ready2;
    always_ff @(posedge clk) begin
        if (rst || go1)               cnt1 <= 3'd0;
        else if (busy[1] && !done1)   cnt1 <= cnt1 + 3'd1;
    end

    stage #(.W(W + 3)) s2 (.clk, .rst, .in_go(go1), .in_data({d1[W+8:9], d1[8:6]}), .in_need(d1[5:3]),
                           .ready(ready2), .next_ready(ready3), .go(go2), .valid(busy[2]), .data(d2));
    stage #(.W(W))     s3 (.clk, .rst, .in_go(go2), .in_data(d2[W+2:3]), .in_need(d2[2:0]),
                           .ready(ready3), .next_ready(1'b1), .go(out_valid), .valid(busy[3]), .data(out_data));

    assign what = {out_data, d2[W+2:3], d1[W+8:9], d0[W+8:9]};
endmodule
