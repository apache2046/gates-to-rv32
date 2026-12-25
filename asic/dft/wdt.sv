// 看门狗：软件每隔一阵子来喂一次（kick）；软件卡死了没人喂，数到头 bark 就变 1，让系统复位。
// 它平时从不出声，所以它坏了也没人知道：一个很难从外面测出来的电路
module wdt #(
    parameter int N = 24                   // 计数器的位数：2^N - 1 个周期没人喂就叫
) (
    input  logic clk,
    input  logic rst,
    input  logic kick,
    output logic bark
);
    logic [N-1:0] cnt;

    always_ff @(posedge clk) begin
        if (rst || kick) cnt <= '0;
        else if (!bark)  cnt <= cnt + 1'b1;     // 叫了就停在那里，一直叫到有人来喂
    end

    assign bark = &cnt;
endmodule
