// 一根线只在一处赋值，从几个来源里挑用选择器
module drive (
    input  logic       sel,
    input  logic [7:0] a,
    input  logic [7:0] b,
    output logic [7:0] y
);
    assign y = sel ? b : a;
endmodule
