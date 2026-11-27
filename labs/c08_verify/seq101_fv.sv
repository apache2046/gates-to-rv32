// 练习 8.2：用形式验证证明第 6 章的序列检测器，对“所有”输入序列都对。
// 参考模型已经写好：last3 记着最近进来的三位。请把那条断言换成真正的性质。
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
            a_hit: assert (hit == 1'b0);        // TODO：现在这条说“hit 永远是 0”，显然不对。换成正确的性质
        end
    end
endmodule
