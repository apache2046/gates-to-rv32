// 练习 slowwdt：每 8 个 clk 周期才数一次的看门狗。
// 功能是对的，可是计数器的时钟是自己分频出来的，插 scan chain 的脚本不收。
// 改成所有触发器都直接用 clk，功能不变。
module wdt #(
    parameter int N = 8
) (
    input  logic clk,
    input  logic rst,
    input  logic kick,
    output logic bark
);
    logic [2:0]   div;
    logic         slow_clk, clear;
    logic [N-1:0] cnt;

    always_ff @(posedge clk) begin
        if (rst) div <= '0;
        else     div <= div + 1'b1;
    end
    assign slow_clk = div[2];

    // kick 可能只有一个快周期那么宽，先记下来，等慢时钟看见
    always_ff @(posedge clk) begin
        if (rst || kick)       clear <= 1'b1;
        else if (div == 3'd4)  clear <= 1'b0;
    end

    always_ff @(posedge slow_clk) begin
        if (clear)      cnt <= '0;
        else if (!bark) cnt <= cnt + 1'b1;
    end

    assign bark = &cnt;
endmodule
