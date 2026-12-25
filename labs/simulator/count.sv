// 一个计数器和它的测试台，写在一起。count.py 是同一段内容的 minisim 版本
`timescale 1ns/1ns
module tb_count;
    logic       clk = 1'b0;
    logic       rst;
    logic [3:0] q, prev, sum;

    always #5 clk = ~clk;

    initial begin
        rst = 1'b1;
        repeat (2) @(negedge clk);
        rst = 1'b0;
    end

    always_ff @(posedge clk) begin
        if (rst) q <= 4'd0;
        else     q <= q + 4'd1;
    end

    always_ff @(posedge clk) prev <= q;

    always_comb sum = q + prev;

    initial begin
        $dumpfile("build/count.vcd");
        $dumpvars(0, tb_count);
        #200 $finish(0);
    end
endmodule
