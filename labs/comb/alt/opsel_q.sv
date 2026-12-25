// 和 opsel.sv 同一个电路，全部写在一条 assign 里
module opsel (
    input  logic [1:0] op,
    input  logic [7:0] a,
    input  logic [7:0] b,
    output logic [7:0] y
);
    assign y = (op == 2'b00) ? a + b :
               (op == 2'b01) ? a - b :
               (op == 2'b10) ? a & b : a | b;
endmodule
