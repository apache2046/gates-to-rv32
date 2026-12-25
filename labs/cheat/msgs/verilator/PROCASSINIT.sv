// 找：%Warning-PROCASSINIT
// 意思：声明时给了初值，又在 `always` 里赋值
// 办法：测试台里没关系，关掉它；设计里改用复位
module t (input logic clk, output logic [3:0] q);
    logic [3:0] cnt = 4'd0;
    always_ff @(posedge clk) cnt <= cnt + 4'd1;
    assign q = cnt;
endmodule
