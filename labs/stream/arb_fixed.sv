// N 路合成一路，固定优先级：编号小的永远先走。每一路都是 valid / ready。
// 锁定：选中了却没被收下，就一直是它，直到收下为止。
module arb_fixed #(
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
    logic [N-1:0] pick, grant, grant_q;
    logic         locked;

    assign pick  = in_valid & (~in_valid + 1'b1);      // x & -x：只留下最低的那个 1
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
            locked  <= 1'b0;
            grant_q <= '0;
        end else begin
            locked  <= out_valid && !out_ready;
            grant_q <= grant;
        end
    end
endmodule
