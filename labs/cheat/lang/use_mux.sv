// 用到了 mux2，但不去 include 它：编译时把两个文件都交给工具就行
module use_mux (
    input  logic [7:0] a,
    input  logic [7:0] b,
    input  logic       sel,
    output logic [7:0] y
);
    mux2 u (.a, .b, .sel, .y);
endmodule
