// 四选一，写法四：四个字节排成一个 4 × 8 位的向量，用 sel 当下标
module mux4 (
    input  logic [7:0] d0, d1, d2, d3,
    input  logic [1:0] sel,
    output logic [7:0] y
);
    logic [3:0][7:0] d;
    assign d = {d3, d2, d1, d0};
    assign y = d[sel];
endmodule
