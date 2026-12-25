// 工具：Icarus
// 现象：崩溃
// 说明：非打包的数组整个用 `<=` 赋值
// 改法：用循环一个一个赋
module t;
    logic clk = 1'b0;
    logic [7:0] a [4], b [4];
    always @(posedge clk) b <= a;
    initial begin
        for (int i = 0; i < 4; i++) a[i] = 8'(i);
        #1 clk = 1'b1;
        #1 if (b[3] === 8'd3) $display("PASS");
    end
endmodule
