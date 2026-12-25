// 测试台零件：上游。依次送出 START、START+1、START+2 ……
//   pct     手里空着的时候，每个周期有百分之几的机会拿出下一个数；100 就是一直有
//   limit   一共送几个
// 它守规矩：举起 valid 之后，没被收下就不撤、不改。
// valid 为 0 时 data 给 x：谁在这时候用了 data，马上就会露馅。
`timescale 1ns/1ps
module rand_src #(
    parameter int WIDTH = 8,
    parameter int START = 0
) (
    input  logic             clk,
    input  logic             rst,
    input  int               pct,
    input  int               limit,
    output logic             valid,
    input  logic             ready,
    output logic [WIDTH-1:0] data,
    output int               sent           // 已经被收下几个
);
    logic took;                             // 刚过去的那个上升沿上，手里的数被收走了
    int   next;                             // 下一个要送的是第几个

    always @(posedge clk) took <= !rst && valid && ready;

    always @(negedge clk) begin
        if (rst) begin
            valid <= 1'b0;
            data  <= 'x;
            next  <= 0;
            sent  <= 0;
        end else begin
            if (took) sent <= sent + 1;
            if (took || !valid) begin       // 手里空了，才能换
                if (next < limit && int'($urandom % 100) < pct) begin
                    valid <= 1'b1;
                    data  <= WIDTH'(START + next);
                    next  <= next + 1;
                end else begin
                    valid <= 1'b0;
                    data  <= 'x;
                end
            end
        end
    end
endmodule
