// 练习 stage：写出一级流水的三个信号。里面的东西要做 need 个周期（至少 1），做完了、下一级又腾得出位置，才往前走。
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

    // 改这三行。现在的写法是：每件东西只待一个周期，也不管下一级收不收得下
    //   done    这件东西在这一级做完了吗（left 是还要几个周期，算上现在这一个）
    //   go      它这个周期走不走
    //   ready   前一级的东西这个周期能不能走进来：里面空着能进，正好要空出来也能进
    assign done  = 1'b1;
    assign go    = valid;
    assign ready = 1'b1;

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
