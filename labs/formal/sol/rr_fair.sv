// 参考答案：数一数等待期间别人走了几次，断言它不会到 N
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
            // 没在等，或者轮到了：归零。走了一个，却不是我：加一
            if (rst || !in_valid[i] || in_ready[i]) passed[i] <= 3'd0;
            else if (out_valid && out_ready)        passed[i] <= passed[i] + 3'd1;
        end
        always @(posedge clk) begin
            if (!first && !rst) a_fair: assert (passed[i] < 3'(N));
        end
    end
endmodule
