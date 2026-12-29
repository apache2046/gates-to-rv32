// ALU 换成 asic/hand/gate 一位一位搭的那一份：端口和 cpu/common/alu.sv 一样，综合时是个黑盒子，综合完再把网表接进来（nets.py）。
module alu (
    input  logic [31:0]       a, b,
    input  alu_pkg::alu_op_t  op,
    output logic [31:0]       y
);
    alu_cells cells (.a, .b, .op (op), .y);
endmodule

(* blackbox *)
module alu_cells (
    input  logic [31:0] a, b,
    input  logic [3:0]  op,
    output logic [31:0] y
);
endmodule
