// 故意写错的一份，用来检验测试台
module arb_rr #(
    parameter int N = 4
) (
    input  logic         clk,
    input  logic         rst,
    input  logic [N-1:0] req,
    input  logic         take,                  // 1：这次的授权用掉了，该轮到下一家
    output logic [N-1:0] gnt                    // 独热；没有请求时全 0
);
    logic [N-1:0] mask, hi;                     // mask：编号比上次赢家大的那些位是 1

    assign hi  = req & mask;
    assign gnt = (hi != '0) ? hi  & ~(hi  - 1'b1)       // 两处都是“只留最低位的 1”
                            : req & ~(req - 1'b1);

    always_ff @(posedge clk) begin
        if (rst)                    mask <= '1;
        else if (take && req != '0) mask <= ~gnt;
    end
endmodule
