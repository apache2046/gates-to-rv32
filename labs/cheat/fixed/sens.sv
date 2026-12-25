// always_comb 自己找出读了哪些信号
module sens (
    input  logic       sel,
    input  logic [7:0] a,
    input  logic [7:0] b,
    output logic [7:0] y
);
    always_comb
        y = sel ? b : a;
endmodule
