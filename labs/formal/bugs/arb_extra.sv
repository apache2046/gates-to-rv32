// N 路合成一路的 round-robin 仲裁器，每一路都是 valid / ready。和 labs/sva 里的是同一份。
// 轮流：上一次中选的排到最后。锁定：选中了却没被收下，就一直是它，直到收下为止。
module arb_rr #(
    parameter int N     = 4,
    parameter int WIDTH = 8
) (
    input  logic                    clk,
    input  logic                    rst,
    input  logic [N-1:0]            in_valid,
    output logic [N-1:0]            in_ready,
    input  logic [N-1:0][WIDTH-1:0] in_data,
    output logic                    out_valid,
    input  logic                    out_ready,
    output logic [WIDTH-1:0]        out_data
);
    logic [N-1:0] mask;                 // 排在上次中选者后面的那几路
    logic [N-1:0] later, pick, grant, grant_q;
    logic         locked;

    // x & -x 只留下最低的那个 1。先在 mask 里找，没有再从头找
    assign later = in_valid & mask;
    assign pick  = (later != '0) ? (later & (~later + 1'b1)) : (in_valid & (~in_valid + 1'b1));
    assign grant = locked ? grant_q : pick;

    assign out_valid = |in_valid;
    assign in_ready  = grant & {N{out_ready}};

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
            locked  <= out_valid && !out_ready;
            grant_q <= grant;
            if (out_valid && out_ready) mask <= (grant[0] && !mask[0]) ? '1 : ~(grant | (grant - 1'b1));
        end
    end
endmodule
