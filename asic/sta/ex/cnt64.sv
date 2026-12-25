// 练习 cnt64：带使能的 64 位计数器。
// 每个周期的 q 都要和现在这个写法完全一样，最短的周期降到 1.30 ns 以下（图快的配方，典型角）。可以多用几只触发器。
// RESET 是复位以后的值，测试台靠它把计数器放到各种快要进位的地方。
module cnt64 #(
    parameter logic [63:0] RESET = 64'd0
) (
    input  logic        clk,
    input  logic        rst,
    input  logic        en,
    output logic [63:0] q
);
    always_ff @(posedge clk) begin
        if (rst)     q <= RESET;
        else if (en) q <= q + 64'd1;
    end
endmodule
