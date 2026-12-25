// 有符号“小于”的四种写法，功能完全一样。在别人的代码里四种都会遇到
module lt_ways #(
    parameter int N = 8
) (
    input  logic [N-1:0] a,
    input  logic [N-1:0] b,
    output logic         by_case,
    output logic         by_flags,
    output logic         by_extend,
    output logic         by_flip
);
    logic [N-1:0] d;
    logic         overflow;
    logic [N:0]   wide;

    assign d        = a - b;
    assign overflow = (a[N-1] != b[N-1]) && (d[N-1] != a[N-1]);
    assign wide     = {a[N-1], a} - {b[N-1], b};

    assign by_case   = (a[N-1] == b[N-1]) ? d[N-1] : a[N-1];                // 同号看差，异号看 a
    assign by_flags  = d[N-1] ^ overflow;                                   // 负标志 ^ 溢出标志
    assign by_extend = wide[N];                                             // 多扩一位符号再减，就不会溢出
    assign by_flip   = {~a[N-1], a[N-2:0]} < {~b[N-1], b[N-2:0]};           // 符号位取反，当无符号数比

    logic unused;
    assign unused = &{1'b0, wide[N-1:0]};
endmodule
