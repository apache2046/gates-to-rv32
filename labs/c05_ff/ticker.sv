// 每 DIV 拍做一次事：不另造一个慢时钟，而是数拍子，数到了给一拍的 tick，别的寄存器拿它当使能。
module ticker #(
    parameter int DIV = 10
) (
    input  logic       clk,
    input  logic       rst,
    output logic       tick,        // 每 DIV 拍里有一拍是 1
    output logic [3:0] count,       // 慢慢数的计数器：每来一个 tick 加 1
    output logic       last         // count 数到 15 了（给别的逻辑用的标志）
);
    logic [$clog2(DIV)-1:0] div;

    always_ff @(posedge clk) begin
        if (rst)       div <= '0;
        else if (tick) div <= '0;
        else           div <= div + 1'b1;
    end

    assign tick = (div == $clog2(DIV)'(DIV - 1));

    always_ff @(posedge clk) begin          // 还是用 clk；tick 只决定这一拍更新不更新
        if (rst)       count <= '0;
        else if (tick) count <= count + 1'b1;
    end

    always_ff @(posedge clk) last <= (count == 4'd15);
endmodule
