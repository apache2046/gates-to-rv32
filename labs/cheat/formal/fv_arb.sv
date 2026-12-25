// 仲裁器的四条规矩。who 由求解器任选，所以对每一家都成立
module fv_arb #(
    parameter int N = 4
) (
    input logic         clk,
    input logic         rst,
    input logic [N-1:0] req,
    input logic         take
);
    logic [N-1:0] gnt;
    arb_rr #(.N(N)) dut (.clk, .rst, .req, .take, .gnt);

    logic started = 1'b0;
    always_ff @(posedge clk) started <= 1'b1;
    always_comb if (!started) assume (rst);

    (* anyconst *) logic [$clog2(N)-1:0] who;
    logic [2:0] lost;                           // who 一直在要，眼看着别家拿走了几次
    always_ff @(posedge clk) begin
        if (rst || !req[who] || (take && gnt[who])) lost <= 3'd0;
        else if (take)                              lost <= lost + 3'd1;
    end

    always_ff @(posedge clk) if (started && !rst) begin
        assert ((gnt & (gnt - 1'b1)) == '0);    // 最多授权给一家
        assert ((gnt & ~req) == '0);            // 没有请求的不许得到
        assert (req == '0 || gnt != '0);        // 有人要，就一定有人得到
        assert (lost < 3'(N));                  // 公平：最多让别家 N-1 次
        cover  (lost == 3'(N - 1) && gnt[who]); // 真的有让满 N-1 次才轮到的
    end
endmodule
