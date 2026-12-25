// 4 位超前进位单元：不等任何人，从四对 (g, p) 和最低位的进位直接写出后面的进位
module lcu4 (
    input  logic [3:0] g, p,
    input  logic       c0,
    output logic [3:1] c,                   // 进入第 1、2、3 位的进位
    output logic       gg, pp               // 把 4 位看成一整块：它产生进位吗，传播进位吗
);
    assign c[1] = g[0] | (p[0] & c0);
    assign c[2] = g[1] | (p[1] & g[0]) | (p[1] & p[0] & c0);
    assign c[3] = g[2] | (p[2] & g[1]) | (p[2] & p[1] & g[0]) | (p[2] & p[1] & p[0] & c0);
    assign gg   = g[3] | (p[3] & g[2]) | (p[3] & p[2] & g[1]) | (p[3] & p[2] & p[1] & g[0]);
    assign pp   = p[3] & p[2] & p[1] & p[0];
endmodule
