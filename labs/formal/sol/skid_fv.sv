// 参考答案：盯着的那个要是前面还有一个，它就一定在备用格里，前面那个在输出格里
module skid_fv #(
    parameter int WIDTH = 8
) (
    input logic             clk,
    input logic             rst,
    input logic             in_valid,
    input logic [WIDTH-1:0] in_data,
    input logic             out_ready,
    input logic             pick                // 求解器用它任选一次写入
);
    logic             in_ready, out_valid;
    logic [WIDTH-1:0] out_data;

    skid2 #(.WIDTH(WIDTH)) dut (.*);

    // 从复位开始
    logic first;
    initial first = 1'b1;
    always @(posedge clk) begin
        first <= 1'b0;
        if (first) assume (rst);
    end

    // 盯住任意一个数据
    logic             tracking;
    logic             ahead;                    // 它前面还有没有一个
    logic [WIDTH-1:0] picked;
    initial tracking = 1'b0;
    always @(posedge clk) begin
        if (rst) begin
            tracking <= 1'b0;
        end else if (!tracking) begin
            if (in_valid && in_ready && pick) begin
                tracking <= 1'b1;
                picked   <= in_data;
                ahead    <= out_valid && !out_ready;
            end
        end else if (out_valid && out_ready) begin
            ahead    <= 1'b0;
            tracking <= ahead;
        end
    end

    always @(posedge clk)
        if (!rst && !first && tracking && !ahead)
            a_data: assert (out_valid && out_data == picked);

    // 不变式
    always @(posedge clk) begin
        if (!rst && !first) begin
            // 备用格有东西的时候，输出格一定也有
            i_order: assert (!dut.spare_v || dut.main_v);
            // 前面还有一个：那个在输出格，盯着的在备用格
            if (tracking && ahead)
                i_spare: assert (dut.spare_v && dut.spare_d == picked);
        end
    end
endmodule
