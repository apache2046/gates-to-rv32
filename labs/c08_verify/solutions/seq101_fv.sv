// 练习 8.2 参考答案
module seq101_fv (
    input logic clk,
    input logic rst,
    input logic din
);
    logic       hit;
    logic [2:0] last3;

    seq101 dut (.*);

    // 从复位开始
    logic started = 1'b0;
    always_ff @(posedge clk) started <= 1'b1;
    always @(posedge clk) if (!started) assume (rst);

    // 参考模型：最近三位
    always_ff @(posedge clk) begin
        if (rst) last3 <= 3'b000;
        else     last3 <= {last3[1:0], din};
    end

    always @(posedge clk) begin
        if (!rst) begin
            a_hit: assert (hit == (last3 == 3'b101));
        end
    end
endmodule
