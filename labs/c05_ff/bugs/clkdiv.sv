// 不要这样写：把分频得到的信号当成时钟用。
// 仿真里它和 ticker.sv 数得一样，但电路里多出了第二个时钟。
module ticker #(
    parameter int DIV = 10
) (
    input  logic       clk,
    input  logic       rst,
    output logic       tick,
    output logic [3:0] count,
    output logic       last
);
    logic [$clog2(DIV)-1:0] div;
    logic                   slow_clk;

    always_ff @(posedge clk) begin
        if (rst)       div <= '0;
        else if (tick) div <= '0;
        else           div <= div + 1'b1;
    end

    assign tick = (div == $clog2(DIV)'(DIV - 1));

    always_ff @(posedge clk) slow_clk <= tick;              // 一个由触发器输出的“慢时钟”

    always_ff @(posedge slow_clk or posedge rst) begin      // 错在这里：count 用的是 slow_clk
        if (rst) count <= '0;
        else     count <= count + 1'b1;
    end

    always_ff @(posedge clk) last <= (count == 4'd15);      // clk 的触发器去读 slow_clk 的触发器
endmodule
