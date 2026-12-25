// 练习 absdiff 的标准：你的电路要和它在任何输入下都相等。只用来比较功能，不参加面积比赛
module absdiff (
    input  logic [31:0] a,
    input  logic [31:0] b,
    output logic [31:0] y
);
    assign y = (a > b) ? a - b : b - a;
endmodule
