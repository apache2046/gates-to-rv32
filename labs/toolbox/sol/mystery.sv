// f：p、q 不同的时候为 1；g：r 选择送出 f 还是 q
module mystery (
    input  logic p,
    input  logic q,
    input  logic r,
    output logic f,
    output logic g
);
    assign f = p ^ q;
    assign g = r ? q : f;
endmodule
