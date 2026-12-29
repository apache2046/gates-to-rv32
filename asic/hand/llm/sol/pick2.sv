// 练习 pick2：16 个请求里，编号最小的两个。a 是最小的，b 是第二小的，都是独热；
// 不够两个时，没有的那一个全是 0。
module pick2 (
    input  logic [15:0] req,
    output logic [15:0] a,
    output logic [15:0] b
);
    logic [15:0] rest;
    assign a    = req & (~req + 16'd1);     // 取反再加一，进位停在最低的那个 1
    assign rest = req & ~a;
    assign b    = rest & (~rest + 16'd1);
endmodule
