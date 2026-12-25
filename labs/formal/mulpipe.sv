// 带握手的两级流水乘法器：第一级存操作数，第二级存乘积。下游不收，整条就停住。
// 要证明的都是乘法器周围的事：不丢、不多、等待期间结果不变。乘法本身对不对，不在这里查。
module mulpipe #(
    parameter int N = 32
) (
    input  logic           clk,
    input  logic           rst,
    input  logic           in_valid,
    output logic           in_ready,
    input  logic [N-1:0]   a, b,
    output logic           out_valid,
    input  logic           out_ready,
    output logic [2*N-1:0] y
);
    logic         v1, move1, move2;
    logic [N-1:0] a1, b1;

    assign move2    = !out_valid || out_ready;      // 第二级空着，或者正要空出来
    assign move1    = !v1 || move2;
    assign in_ready = move1;

    always_ff @(posedge clk) begin
        if (rst) begin
            v1        <= 1'b0;
            out_valid <= 1'b0;
        end else begin
            if (move1) v1        <= in_valid;
            if (move2) out_valid <= v1;
        end
    end

    always_ff @(posedge clk) begin
        if (move1) begin
            a1 <= a;
            b1 <= b;
        end
        if (move2) y <= a1 * b1;
    end

`ifdef FORMAL
    logic           first, held;
    logic [2*N-1:0] y_was;
    logic [1:0]     inside;                         // 按握手记录，里面应当有几个
    initial begin
        first = 1'b1;
        held  = 1'b0;
    end
    always @(posedge clk) begin
        first  <= 1'b0;
        if (first) assume (rst);
        held   <= !rst && out_valid && !out_ready;
        y_was  <= y;
        inside <= rst ? 2'd0 : inside + 2'(in_valid && in_ready) - 2'(out_valid && out_ready);
        if (!first && !rst) begin
            a_stable: assert (!held || (out_valid && y == y_was));
            a_count:  assert (inside == 2'(v1) + 2'(out_valid));
        end
    end
`endif
endmodule
