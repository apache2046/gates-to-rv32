// 三个输入里只要有一个为 1，y 就为 1
module or3 (
    input  logic a,
    input  logic b,
    input  logic c,
    output logic y
);
    assign y = a | b | c;
endmodule
