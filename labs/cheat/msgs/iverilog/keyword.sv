// 找：[Ss]yntax error
// 意思：名字用了保留字。它不会说“这是保留字”，只说语法错误
// 办法：换个名字。容易撞上的见[[#keywords|这些名字不能用]]
module t (input logic clk, input logic [7:0] d, output logic [7:0] y);
    logic [7:0] before;
    always_ff @(posedge clk) before <= d;
    assign y = before;
endmodule
