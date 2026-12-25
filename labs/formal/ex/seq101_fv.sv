// 练习：证明序列检测器对所有输入序列都对。
// 环境和参考模型都写好了，只有最后那条断言是错的：它说“hit 永远是 0”。把它换成正确的性质。
module seq101_fv (
    input logic clk,
    input logic rst,
    input logic din
);
    logic       hit;
    logic [2:0] last3;                  // 参考模型：最近进来的三位，last3[0] 是最新的一位

    seq101 dut (.*);

    // 从复位开始，之后 rst 和 din 都由求解器随便给
    logic first;
    initial first = 1'b1;
    always @(posedge clk) begin
        first <= 1'b0;
        if (first) assume (rst);
    end

    always @(posedge clk) begin
        if (rst) last3 <= 3'b000;
        else     last3 <= {last3[1:0], din};
    end

    always @(posedge clk)
        if (!first) a_hit: assert (hit == 1'b0);        // TODO
endmodule
