// 轮流仲裁器（round-robin）：几个请求同时来，从上次给过的那一位的下一位开始找，谁都不会一直等下去。
// URGENT 里为 1 的请求排在所有人前面，留给“晚了就出错”的主设备（比如显示）；它们自己要保证不会一直占着。
module arb_rr #(
    parameter int           N      = 4,
    parameter logic [N-1:0] URGENT = '0
) (
    input  logic         clk,
    input  logic         rst,
    input  logic [N-1:0] req,
    input  logic         take,         // 这个周期真的按 grant 行事了，记住它
    output logic [N-1:0] grant         // 独热；没有请求时全 0
);
    logic [N-1:0] last;                // 排队的人里，上次给了谁（独热）
    logic [N-1:0] above, hi, urgent, from;

    assign above  = ~(last | (last - 1'b1));       // 比 last 高的那些位
    assign hi     = req & above;
    assign urgent = req & URGENT;

    // 先看急的；再看上次那位后面的；都没有，就从头找
    assign from  = (urgent != '0) ? urgent : (hi != '0) ? hi : req;
    assign grant = from & (~from + 1'b1);          // 只留最低的一个 1

    // 急的插队之后，排队的次序不变：不然每插一次队，就又从头轮起，后面的人可能永远等不到
    always_ff @(posedge clk) begin
        if (rst)                                         last <= N'(1) << (N - 1);
        else if (take && grant != '0 && urgent == '0)    last <= grant;
    end
endmodule
