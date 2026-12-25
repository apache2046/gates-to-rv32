// 二选一，写成四个门。第一个手工分析故障的电路：线少，8 组输入全部列得出来
module mux2 (
    input  logic a,
    input  logic b,
    input  logic sel,
    output logic y
);
    logic n, t, u;

    assign n = ~sel;
    assign t = a & n;          // sel = 0 时放行 a
    assign u = b & sel;        // sel = 1 时放行 b
    assign y = t | u;
endmodule
