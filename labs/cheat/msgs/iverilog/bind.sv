// 找：Unable to bind
// 意思：这个名字没有声明过，或者声明在后面
// 办法：先查拼写；声明要写在第一次使用之前
module t (input logic clk, d, output logic q);
    always_ff @(posedge clk) q <= dd;
endmodule
