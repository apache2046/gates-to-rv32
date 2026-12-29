// 自检用：八位加法器，和手工网表比对
module add8 (
    input  logic [7:0] a, b,
    output logic [8:0] s
);
    assign s = {1'b0, a} + {1'b0, b};
endmodule
