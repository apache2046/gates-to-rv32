// 加法的“标准答案”：一个加号，由综合工具决定怎么做
module adder #(
    parameter int N = 32
) (
    input  logic [N-1:0] a, b,
    input  logic         cin,
    output logic [N-1:0] sum,
    output logic         cout
);
    assign {cout, sum} = {1'b0, a} + {1'b0, b} + (N+1)'(cin);
endmodule
