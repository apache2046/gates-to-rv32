// 练习：证明 round-robin 仲裁器不会饿死任何一路。
// “总有一天会轮到”没有期限，在有限的几步之内永远说不上违反。
// 换成有期限的说法：一路开始等之后，别人最多先走 N - 1 次。
module rr_fair #(
    parameter int N = 4
) (
    input logic         clk,
    input logic         rst,
    input logic [N-1:0] in_valid,
    input logic         out_ready
);
    logic [N-1:0]      in_ready;
    logic [N-1:0][7:0] in_data;
    logic              out_valid;
    logic [7:0]        out_data;

    arb_rr #(.N(N)) dut (.*);
    assign in_data = '0;                        // 公平不公平，和数据没有关系

    // 从复位开始
    logic first;
    initial first = 1'b1;
    always @(posedge clk) begin
        first <= 1'b0;
        if (first) assume (rst);
    end

    // 合同：请求举起来之后，没被收下就不许放下
    logic [N-1:0] waiting;                      // 上一个周期在请求，却没有被收下
    always @(posedge clk) begin
        waiting <= rst ? '0 : in_valid & ~in_ready;
        if (!first && !rst) assume ((waiting & ~in_valid) == '0);
    end

    logic [N-1:0][2:0] passed;                  // 第 i 路正在等的时候，已经让别人先走了几次
    for (genvar i = 0; i < N; i++) begin : g_port
        always @(posedge clk) begin
            // TODO 1：什么时候归零？什么时候加一？
            passed[i] <= 3'd0;
        end
        always @(posedge clk) begin
            // TODO 2：把 1'b1 换成真正的性质
            if (!first && !rst) a_fair: assert (1'b1);
        end
    end
endmodule
