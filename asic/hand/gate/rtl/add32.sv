// 32 位加法，33 位结果。工具这一边就从这一行开始
module add32 (
    input  logic [31:0] a, b,
    output logic [32:0] s
);
    assign s = {1'b0, a} + {1'b0, b};
endmodule
