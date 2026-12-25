// 练习：四路合一路，但一包数据不许被别人插进来。
// in_last 为 1 的那个数是一包的最后一个。
//   · 一包开始之后，直到它的最后一个数被收下，出口都归这一路；哪怕它中途停下来歇几个周期，别人也不能插队
//   · 包与包之间轮流：一路正在等的时候，最多看着别的三路各走一包
//   · 出口上照样守握手的三条规矩
// 现在它是一个普通的 round-robin 仲裁器，每个数都重新选一次，几包数据会搅在一起。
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
    logic         locked;

    assign later = in_valid & mask;
    assign pick  = (later != '0) ? (later & (~later + 1'b1)) : (in_valid & (~in_valid + 1'b1));
    assign grant = locked ? grant_q : pick;

    assign out_valid = |in_valid;
    assign in_ready  = grant & {N{out_ready}};
    assign out_last  = |(in_last & grant);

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
            if (out_valid && out_ready) mask <= ~(grant | (grant - 1'b1));
        end
    end
endmodule
