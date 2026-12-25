// 流水线的一级，自己管自己：里面的东西要做 need 个周期（至少 1），做完了、下一级又腾得出位置，才往前走。
module stage #(
    parameter int W = 8
) (
    input  logic         clk,
    input  logic         rst,
    // 前一级
    input  logic         in_go,         // 前一级的东西这个周期走进来
    input  logic [W-1:0] in_data,
    input  logic [2:0]   in_need,
    output logic         ready,         // 我这里腾得出位置
    // 后一级
    input  logic         next_ready,
    output logic         go,            // 我这里的东西这个周期走出去
    output logic         valid,
    output logic [W-1:0] data
);
    logic [2:0] left;                   // 还要几个周期，算上现在这一个
    logic       done;

    assign done  = (left == 3'd1);
    assign go    = valid && done && next_ready;
    assign ready = !valid || go;

    always_ff @(posedge clk) begin
        if (rst)        valid <= 1'b0;
        else if (ready) valid <= in_go;

        if (ready) begin                // 有位置才收新的；没有东西来就是收进一个空位
            data <= in_data;
            left <= in_need;
        end else if (!done) begin
            left <= left - 3'd1;
        end
    end
endmodule
