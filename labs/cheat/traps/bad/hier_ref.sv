// 工具：Yosys
// 现象：只警告
// 说明：设计里直接引用子模块内部的信号 `u.cnt`，被当成一根没人驱动的线
// 改法：从端口引出来。测试台里可以这样用
module sub (input logic clk, output logic q);
    logic [3:0] cnt;
    always_ff @(posedge clk) cnt <= cnt + 4'd1;
    assign q = cnt[3];
endmodule
module t (input logic clk, output logic q, output logic [3:0] y);
    sub u (.clk, .q);
    assign y = u.cnt;
endmodule
