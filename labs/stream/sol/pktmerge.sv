// 四路合一路，一包数据不许被别人插进来
module pktmerge #(
    parameter int N     = 4,
    parameter int WIDTH = 8
) (
    input  logic                    clk,
    input  logic                    rst,
    input  logic [N-1:0]            in_valid,
    output logic [N-1:0]            in_ready,
    input  logic [N-1:0][WIDTH-1:0] in_data,
    input  logic [N-1:0]            in_last,
    output logic                    out_valid,
    input  logic                    out_ready,
    output logic [WIDTH-1:0]        out_data,
    output logic                    out_last
);
    logic [N-1:0] mask, later, pick, grant, grant_q;
    logic         locked, done;

    assign later = in_valid & mask;
    assign pick  = (later != '0) ? (later & (~later + 1'b1)) : (in_valid & (~in_valid + 1'b1));
    assign grant = locked ? grant_q : pick;

    assign out_valid = |(in_valid & grant);              // 锁住的那一路歇着，出口就空着，不看别人
    assign in_ready  = grant & {N{out_ready}};
    assign out_last  = |(in_last & grant);
    assign done      = out_valid && out_ready && out_last;

    always_comb begin
        out_data = '0;
        for (int i = 0; i < N; i++)
            if (grant[i]) out_data = out_data | in_data[i];
    end

    always_ff @(posedge clk) begin
        if (rst) begin
            mask    <= '0;
            locked  <= 1'b0;
            grant_q <= '0;
        end else begin
            grant_q <= grant;
            if (done)           locked <= 1'b0;          // 最后一个数走了，才放手
            else if (out_valid) locked <= 1'b1;          // 一包开了头，就一直是它
            if (out_valid && out_ready) mask <= ~(grant | (grant - 1'b1));
        end
    end
endmodule
