// 32 位加法器，带进位输出。怎样搭由综合工具决定
module add32 (
    input  logic [31:0] a, b,
    output logic [32:0] s
);
    assign s = {1'b0, a} + {1'b0, b};
endmodule
