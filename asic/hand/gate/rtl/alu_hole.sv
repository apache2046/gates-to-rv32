// ALU 的空壳：只有端口。综合处理器时用它占位，好量出 ALU 四周的时序（context.py）
(* blackbox *)
module alu (
    input  logic [31:0]      a,
    input  logic [31:0]      b,
    input  alu_pkg::alu_op_t op,
    output logic [31:0]      y
);
endmodule
