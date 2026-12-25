// 会排队的售货机：卖出一瓶，先记进 FIFO；说完一句，再取下一句。
//   vending、say、uart_tx 都是状态机那一章的（../fsm），一行没有改。
module kioskq #(
    parameter int CLKS_PER_BIT = 16,
    parameter int DEPTH        = 4          // 最多排几句。2 的幂，不小于 2
) (
    input  logic clk,
    input  logic rst,
    input  logic coin5,
    input  logic coin10,
    output logic tx,
    output logic missed                     // 高一个周期：队也排满了，这一瓶没有报出去
);
    logic       vend, change;
    logic       room, waiting, plus5;
    logic       busy, valid, ready;
    logic [7:0] data;

    vending u_vend (.clk, .rst, .coin5, .coin10, .vend, .change);

    fifo #(.WIDTH(1), .DEPTH(DEPTH)) u_q (  // 每一句只要记一位：找不找零
        .clk, .rst,
        .in_valid (vend),    .in_ready (room),  .in_data (change),
        .out_valid(waiting), .out_ready(1'b1),  .out_data(plus5)
    );

    say u_say (.clk, .rst, .start(waiting && !busy), .plus5, .busy, .valid, .data, .ready);

    uart_tx #(.CLKS_PER_BIT(CLKS_PER_BIT)) u_tx (.clk, .rst, .valid, .data, .ready, .tx);

    assign missed = vend && !room;          // 售货机不会等，满了就只能丢
endmodule
