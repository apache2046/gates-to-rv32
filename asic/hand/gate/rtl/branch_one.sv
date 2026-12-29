// 同一个分支比较器，换一种写法：只做一次减法，三种比较都从它读出来
module branch (
    input  logic [31:0] a, b,
    input  logic [2:0]  f3,
    output logic        cond
);
    logic [32:0] d;
    logic        flip, lt, eq;
    assign flip = !f3[1];                                             // 有符号：两个最高位取反，就能当无符号数比
    assign d    = {1'b0, a[31] ^ flip, a[30:0]} - {1'b0, b[31] ^ flip, b[30:0]};
    assign lt   = d[32];
    assign eq   = (a == b);
    // f3 = 010、011 不会出现，规定和 bgeu 一样
    assign cond = !f3[2] && !f3[1] ? eq ^ f3[0]
                : f3 == 3'b010 || f3 == 3'b011 ? !lt : lt ^ f3[0];
endmodule
