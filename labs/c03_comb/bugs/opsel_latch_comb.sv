// 同一个错误，但用 always_comb 来写：工具会把“这里应该是组合逻辑”当成硬性要求来检查
module opsel (
    input  logic [1:0] op,
    input  logic [7:0] a, b,
    output logic [7:0] y
);
    always_comb begin
        case (op)
            2'b00: y = a + b;
            2'b01: y = a - b;
            2'b10: y = a & b;
        endcase
    end
endmodule
