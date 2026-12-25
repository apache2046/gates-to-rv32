// 8 位减法
module sub8 (
    input  logic [7:0] a, b,
    output logic [7:0] y,
    output logic       carry
);
    assign {carry, y} = {1'b0, a} + {1'b0, ~b};
endmodule
