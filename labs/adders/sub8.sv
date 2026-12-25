// 8 位减法：a - b = a + ~b + 1。carry 是最高位送出来的进位，1 表示够减
module sub8 (
    input  logic [7:0] a, b,
    output logic [7:0] y,
    output logic       carry
);
    assign {carry, y} = {1'b0, a} + {1'b0, ~b} + 9'd1;
endmodule
