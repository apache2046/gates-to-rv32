// 四个输入的一个小式子，用来看综合工具怎样挑单元
module cover_demo (
    input  logic a, b, c, d,
    output logic y
);
    assign y = ((a & b) | c) & ~d;
endmodule
