// 练习 absdiff：两个无符号数之差的绝对值，y = |a - b|。
// 功能已经对了，但它里面有两个减法器。改到面积上限以下，功能不变。
module absdiff (
    input  logic [31:0] a,
    input  logic [31:0] b,
    output logic [31:0] y
);
    assign y = (a > b) ? a - b : b - a;
endmodule
