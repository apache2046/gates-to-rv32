// 仲裁器：几个请求同时来，永远先给编号小的那一个。URGENT 里为 1 的排在所有人前面。
module arb_rr #(
    parameter int           N      = 4,
    parameter logic [N-1:0] URGENT = '0
) (
    input  logic         clk,
    input  logic         rst,
    input  logic [N-1:0] req,
    input  logic         take,
    output logic [N-1:0] grant
);
    logic [N-1:0] urgent, from;
    assign urgent = req & URGENT;
    assign from   = (urgent != '0) ? urgent : req;
    assign grant  = from & (~from + 1'b1);          // 只留最低的一个 1

    logic unused;
    assign unused = &{1'b0, clk, rst, take};
endmodule
