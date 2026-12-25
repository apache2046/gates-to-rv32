// 功能是对的，可是用掉四个乘法块。芯片里只剩一个，改！
// 复数乘法：(a + jb)(c + jd) = (ac − bd) + j(ad + bc)。
module onemul (
    input  logic               clk,
    input  logic               rst,
    input  logic               start,           // 只来一个周期，这时四个输入有效；下个周期它们可能就变了
    input  logic signed [15:0] a,
    input  logic signed [15:0] b,
    input  logic signed [15:0] c,
    input  logic signed [15:0] d,
    output logic               done,            // 结果有效的那个周期给 1，最多可以晚 8 个周期
    output logic signed [32:0] re,
    output logic signed [32:0] im
);
    always_ff @(posedge clk) begin
        done <= start && !rst;
        re   <= a * c - b * d;
        im   <= a * d + b * c;
    end
endmodule
