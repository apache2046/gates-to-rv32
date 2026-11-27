// 按操作码在四种运算里选一种
module opsel (
    input  logic [1:0] op,
    input  logic [7:0] a, b,
    output logic [7:0] y
);
    always_comb begin
        case (op)
            2'b00:   y = a + b;
            2'b01:   y = a - b;
            2'b10:   y = a & b;
            default: y = a | b;
        endcase
    end
endmodule
