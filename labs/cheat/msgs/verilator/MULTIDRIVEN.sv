// 找：%Warning-MULTIDRIVEN|%Error.*MULTIDRIVEN
// 意思：两个 `always` 在给同一个信号赋值
// 办法：合成一处
module t (input logic clk, a, b, output logic q);
    always_ff @(posedge clk) if (a) q <= 1'b1;
    always_ff @(posedge clk) if (b) q <= 1'b0;
endmodule
