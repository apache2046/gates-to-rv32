// 令牌桶：限制平均速率，又允许短时间里连着来几个。
//   level   桶里现在有几个令牌，复位后是满的（MAX 个）
//   grant   req 为 1 而且桶里有令牌，当场就批，下一个周期少一个；桶空了就不批
//   补令牌  每 PERIOD 个周期补一个，补的那一刻桶是满的就不补。计时一直在走，不管桶满不满
//   同一个沿又补又用，level 不变
module bucket #(
    parameter int MAX    = 4,
    parameter int PERIOD = 5
) (
    input  logic       clk,
    input  logic       rst,
    input  logic       req,
    output logic       grant,
    output logic [2:0] level
);
    logic [2:0] timer;
    logic       tick, add;

    assign tick  = (timer == 3'(PERIOD - 1));
    assign add   = tick && (level != 3'(MAX));
    assign grant = req && (level != 3'd0);

    always_ff @(posedge clk) begin
        if (rst) begin
            timer <= 3'd0;
            level <= 3'(MAX);
        end else begin
            timer <= tick ? 3'd0 : timer + 3'd1;
            if (add && !grant) level <= level + 3'd1;
            if (grant && !add) level <= level - 3'd1;
        end
    end
endmodule
