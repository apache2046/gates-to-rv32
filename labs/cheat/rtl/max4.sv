// 函数：给一小块组合逻辑起个名字。调用三次，就是三份比较器加选择器
module max4 (
    input  logic [7:0] a,
    input  logic [7:0] b,
    input  logic [7:0] c,
    input  logic [7:0] d,
    output logic [7:0] y
);
    function automatic logic [7:0] max2(input logic [7:0] x, input logic [7:0] z);
        max2 = (x > z) ? x : z;                 // 给函数名赋值就是返回值（Yosys 不认 return）
    endfunction

    assign y = max2(max2(a, b), max2(c, d));
endmodule
