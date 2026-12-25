// 四个 8 位数里取最大的一个。“两个数取大的”写成函数，用三次
module max4 (
    input  logic [7:0] a, b, c, d,
    output logic [7:0] y
);
    function automatic logic [7:0] max2(input logic [7:0] p, input logic [7:0] q);
        max2 = (p > q) ? p : q;     // 给函数名赋值，就是它的返回值
    endfunction

    assign y = max2(max2(a, b), max2(c, d));
endmodule
