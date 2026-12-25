// 每 DIV 个周期做一次事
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
        if (rst || tick) div <= '0;
        else             div <= div + 1'b1;
    end

    assign tick = (div == $clog2(DIV)'(DIV - 1));

    always_ff @(posedge clk) slow_clk <= tick;              // 造出一个“慢时钟”

    always_ff @(posedge slow_clk or posedge rst) begin      // count 用它当时钟
        if (rst) count <= '0;
        else     count <= count + 1'b1;
    end

    always_ff @(posedge clk) last <= (count == 4'd15);
endmodule
