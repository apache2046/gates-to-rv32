// 会说话的售货机：每卖出一瓶，就从串口报一声。三台状态机接力，谁也不用知道别人内部有几个状态。
module kiosk #(
    parameter int CLKS_PER_BIT = 16
) (
    input  logic clk,
    input  logic rst,
    input  logic coin5,
    input  logic coin10,
    output logic tx,
    output logic missed             // 高一个周期：上一句还没说完又卖出一瓶，这一瓶没有报出去
);
    logic       vend, change;
    logic       busy, valid, ready;
    logic [7:0] data;

    vending u_vend (.clk, .rst, .coin5, .coin10, .vend, .change);

    say u_say (.clk, .rst, .start(vend), .plus5(change), .busy, .valid, .data, .ready);

    uart_tx #(.CLKS_PER_BIT(CLKS_PER_BIT)) u_tx (.clk, .rst, .valid, .data, .ready, .tx);

    assign missed = vend && busy;
endmodule
