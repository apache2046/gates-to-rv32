// 四种运算。结果拆成绝对值和负号：后面变成十进制的电路只要会处理非负数
module arith (
    input  logic [7:0]  a, b,
    input  logic [1:0]  op,             // 00 加，01 减，10 乘，11 除
    output logic [15:0] mag,            // 结果的绝对值
    output logic        neg,            // 结果是负数
    output logic        div0            // 除以 0
);
    logic       less;
    logic [7:0] diff, quo, prod;

    assign less = (a < b);
    assign diff = less ? b - a : a - b;         // 大的减小的，永远够减
    assign quo  = a / b;
    assign prod = a * b;

    always_comb begin
        case (op)
            2'b00:   mag = {8'd0, a} + {8'd0, b};
            2'b01:   mag = {8'd0, diff};
            2'b10:   mag = {8'd0, prod};
            default: mag = {8'd0, quo};
        endcase
    end
    assign neg  = (op == 2'b01) && less;
    assign div0 = (op == 2'b11) && (b == 8'd0);
endmodule
