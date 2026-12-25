// 老写法：自己列敏感信号，漏了 b
module sens_bad (
    input  logic       sel,
    input  logic [7:0] a,
    input  logic [7:0] b,
    output logic [7:0] y
);
    always @(sel or a)
        y = sel ? b : a;
endmodule
