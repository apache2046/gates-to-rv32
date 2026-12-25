// 给证明用的外壳：什么时候送、送什么、什么时候收，全由求解器随便选。
// 它还可以任选一个写进去的数盯住：前面还有几个、轮到它的时候是不是原样出来。对任选的一个都成立，就是对每一个都成立。
module fifo_fv #(
    parameter int DEPTH = 4
) (
    input logic       clk,
    input logic       rst,
    input logic       in_valid,
    input logic [7:0] in_data,
    input logic       out_ready
);
    localparam int CW = $clog2(DEPTH + 1);
    logic          in_ready, out_valid, push, pop;
    logic [7:0]    out_data;
    logic [CW-1:0] stock;                      // 里面应当有几个
    logic          track;                       // 盯着的那个还在里面
    logic [CW-1:0] ahead;                       // 它前面还有几个
    logic [7:0]    want;                        // 它写进去时的值
    logic          first = 1'b1, waiting = 1'b0;
    logic [7:0]    held;
    (* anyseq *) logic pick;                    // 要不要盯这一个：求解器说了算

    fifo #(.WIDTH(8), .DEPTH(DEPTH)) dut (.clk(clk), .rst(rst), .in_valid(in_valid), .in_ready(in_ready), .in_data(in_data),
                                          .out_valid(out_valid), .out_ready(out_ready), .out_data(out_data));
    assign push = in_valid && in_ready;
    assign pop  = out_valid && out_ready;

    always @(posedge clk) begin
        first   <= 1'b0;
        waiting <= !rst && out_valid && !out_ready;
        held    <= out_data;
        if (rst) begin
            stock <= '0;
            track  <= 1'b0;
        end else begin
            stock <= stock + CW'(push) - CW'(pop);
            if (!track && push && pick) begin
                track <= 1'b1;
                want  <= in_data;
                ahead <= stock - CW'(pop);
            end else if (track && pop) begin
                if (ahead == '0) track <= 1'b0;
                else             ahead <= ahead - 1'b1;
            end
        end
    end

    always @(posedge clk) begin
        if (first) assume (rst);
        else if (!rst) begin
            a_empty: assert (out_valid == (stock != '0));            // 有东西就给，没东西就不给
            a_full:  assert (in_ready == (stock != CW'(DEPTH)));     // 不满就收，满了就不收
            if (track && ahead == '0) a_data: assert (out_data == want);          // 轮到它了：原样出来
            if (waiting) a_hold: assert (out_valid && out_data == held);          // 没被收下，不撤也不改
            c_full:  cover (stock == CW'(DEPTH));
            c_seen:  cover (track && ahead == '0 && pop && want == 8'h5A);
        end
    end
endmodule
