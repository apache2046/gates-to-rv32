// 窄变宽：收 N 个 WIDTH 位的数，拼成一个宽的。先来的放在低位（小端序）
module widen #(
    parameter int WIDTH = 8,
    parameter int N     = 4                       // 不小于 2
) (
    input  logic               clk,
    input  logic               rst,
    input  logic               in_valid,
    output logic               in_ready,
    input  logic [WIDTH-1:0]   in_data,
    output logic               out_valid,
    input  logic               out_ready,
    output logic [N*WIDTH-1:0] out_data
);
    localparam int CW = $clog2(N);
    logic [CW-1:0] cnt;                           // 这一组已经收了几个
    logic          push, last;

    assign in_ready = !out_valid || out_ready;    // 拼好的那个还没人取，就先不收
    assign push     = in_valid && in_ready;
    assign last     = (cnt == CW'(N - 1));

    always_ff @(posedge clk) begin
        if (rst) begin
            cnt       <= '0;
            out_valid <= 1'b0;
        end else begin
            if (push)      cnt       <= last ? '0 : cnt + 1'b1;
            if (in_ready)  out_valid <= push && last;
        end
    end

    // 新来的从最高处进，原来的往下挪：收满 N 个，第一个正好落到最低位
    always_ff @(posedge clk) begin
        if (push) out_data <= {in_data, out_data[N*WIDTH-1:WIDTH]};
    end
endmodule
