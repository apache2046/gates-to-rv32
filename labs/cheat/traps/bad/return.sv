// 工具：Yosys
// 现象：不认
// 说明：函数里写 `return`
// 改法：给函数名赋值
module t (input logic [7:0] a, b, output logic [7:0] y);
    function automatic logic [7:0] max2(input logic [7:0] p, q);
        return (p > q) ? p : q;
    endfunction
    assign y = max2(a, b);
endmodule
