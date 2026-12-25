// 练习 timer 的参考答案
module timer #(
    parameter int N = 10
) (
    input  logic clk,
    input  logic rst,
    input  logic start,
    output logic busy,
    output logic done
);
    // cnt 从 0 数到 N-1，要能装下 N-1。$clog2(1) 是 0，所以 N = 1 单独说
    localparam int W = (N > 1) ? $clog2(N) : 1;

    if (N < 1) begin : g_check
        $error("timer: N must be 1 or more");
    end

    logic [W-1:0] cnt;

    assign done = busy && (cnt == W'(N - 1));

    always_ff @(posedge clk) begin
        if (rst) begin
            busy <= 1'b0;
            cnt  <= '0;
        end else if (busy) begin
            cnt <= cnt + 1'b1;
            if (done) busy <= 1'b0;
        end else if (start) begin
            busy <= 1'b1;
            cnt  <= '0;
        end
    end
endmodule
