// 每 DIV 个周期做一次事。不另造一个慢时钟：数够 DIV 个周期，给出一个周期宽的 tick，
// 别的寄存器仍然用 clk，只是拿 tick 当使能
module ticker #(
    parameter int DIV = 10
) (
    input  logic       clk,
    input  logic       rst,
    output logic       tick,        // 每 DIV 个周期里有一个周期是 1
    output logic [3:0] count,       // 慢慢数的计数器：每来一个 tick 加 1
    output logic       last         // 记下“count 数到 15 了”，给别的逻辑用
);
    logic [$clog2(DIV)-1:0] div;

    always_ff @(posedge clk) begin
        if (rst || tick) div <= '0;
        else             div <= div + 1'b1;
    end

    assign tick = (div == $clog2(DIV)'(DIV - 1));

    always_ff @(posedge clk) begin          // 时钟还是 clk，tick 只决定这个周期更新不更新
        if (rst)       count <= '0;
        else if (tick) count <= count + 1'b1;
    end

    always_ff @(posedge clk) last <= (count == 4'd15);
endmodule
