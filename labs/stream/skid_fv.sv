// 给证明用的外壳，和 fifo_fv 同一个思路。SLICE = 0 查 skid，SLICE = 1 查 regslice。
// 再加两条“性能”的断言：没装满就必须收；上游守规矩的时候，手里有数就必须给
module skid_fv #(
    parameter bit SLICE = 1'b0
) (
    input logic       clk,
    input logic       rst,
    input logic       in_valid,
    input logic [7:0] in_data,
    input logic       out_ready
);
    logic       in_ready, out_valid, push, pop;
    logic [7:0] out_data;
    logic [1:0] stock;                         // 里面应当有几个
    logic       track;                          // 盯着的那个已经收下、还没出去
    logic [1:0] ahead;
    logic [7:0] want;
    logic       first = 1'b1, waiting = 1'b0, in_waiting = 1'b0;
    logic [7:0] held, in_held;
    (* anyseq *) logic pick;

    if (SLICE) begin : g_slice
        regslice #(.WIDTH(8)) dut (.clk(clk), .rst(rst), .in_valid(in_valid), .in_ready(in_ready), .in_data(in_data),
                                   .out_valid(out_valid), .out_ready(out_ready), .out_data(out_data));
    end else begin : g_skid
        skid     #(.WIDTH(8)) dut (.clk(clk), .rst(rst), .in_valid(in_valid), .in_ready(in_ready), .in_data(in_data),
                                   .out_valid(out_valid), .out_ready(out_ready), .out_data(out_data));
    end
    assign push = in_valid && in_ready;
    assign pop  = out_valid && out_ready;

    always @(posedge clk) begin
        first      <= 1'b0;
        waiting    <= !rst && out_valid && !out_ready;
        held       <= out_data;
        in_waiting <= !rst && in_valid && !in_ready;
        in_held    <= in_data;
        if (rst) begin
            stock <= '0;
            track  <= 1'b0;
        end else begin
            stock <= stock + 2'(push) - 2'(pop);
            // skid 里的数可能当场就穿过去了：前面没有别人、这个周期又正好出去，就不用盯
            if (!track && push && pick && !(pop && stock == '0)) begin
                track <= 1'b1;
                want  <= in_data;
                ahead <= stock - 2'(pop);
            end else if (track && pop) begin
                if (ahead == '0) track <= 1'b0;
                else             ahead <= ahead - 1'b1;
            end
        end
    end

    always @(posedge clk) begin
        if (first) assume (rst);
        else if (!rst) begin
            // 上游守规矩：没被收下，就不撤、不改
            if (in_waiting) assume (in_valid && in_data == in_held);
            a_room: assert (in_ready == (stock < (SLICE ? 2'd2 : 2'd1)));
            a_have: assert (out_valid == (stock != '0 || (!SLICE && in_valid)));
            if (track && ahead == '0)      a_data: assert (out_data == want);
            if (!SLICE && stock == '0 && in_valid) a_thru: assert (out_data == in_data);
            if (waiting) a_hold: assert (out_valid && out_data == held);
            c_full: cover (stock == (SLICE ? 2'd2 : 2'd1));
            c_seen: cover (track && pop && ahead == '0 && want == 8'h5A);
        end
    end
endmodule
