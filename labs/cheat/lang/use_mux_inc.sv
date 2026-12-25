// 把整个模块 include 进来：能用，但 mux2.sv 再出现一次就是重复定义
`include "rtl/mux2.sv"
module use_mux (
    input  logic [7:0] a,
    input  logic [7:0] b,
    input  logic       sel,
    output logic [7:0] y
);
    mux2 u (.a, .b, .sel, .y);
endmodule
