// 三种写法的售货机并排放着，喂同样的硬币。要证明的是：复位之后，三份输出永远一样。
// 由 same_vending.sby 使用（make same-vending）。这种证明怎么做、为什么可信，形式验证那一章会讲。
module same_vending (
    input logic clk,
    input logic rst,
    input logic coin5,
    input logic coin10
);
    logic [1:0] y_two, y_one, y_three;

    v_two   u_two   (.clk, .rst, .coin5, .coin10, .vend(y_two[1]),   .change(y_two[0]));
    v_one   u_one   (.clk, .rst, .coin5, .coin10, .vend(y_one[1]),   .change(y_one[0]));
    v_three u_three (.clk, .rst, .coin5, .coin10, .vend(y_three[1]), .change(y_three[0]));

    logic was_reset = 1'b0;                 // 至少复位过一次，之后的输出才有意义
    always_ff @(posedge clk) if (rst) was_reset <= 1'b1;

    always_comb begin
        if (was_reset) begin
            assert (y_one   == y_two);
            assert (y_three == y_two);
        end
    end
endmodule
