// 自动售货机，三段式：前两段和两段式一样，第三段把输出也放进触发器。
module vending (
    input  logic clk,
    input  logic rst,
    input  logic coin5,
    input  logic coin10,
    output logic vend,
    output logic change
);
    typedef enum logic [2:0] {S0, S5, S10, S15, S20} state_t;     // 机器此刻欠顾客多少角
    state_t state, next;

    // 第一段：状态寄存器
    always_ff @(posedge clk) begin
        if (rst) state <= S0;
        else     state <= next;
    end

    // 第二段：下一状态逻辑
    always_comb begin
        next = state;
        case (state)
            S0:       if (coin5) next = S5;  else if (coin10) next = S10;
            S5:       if (coin5) next = S10; else if (coin10) next = S15;
            S10:      if (coin5) next = S15; else if (coin10) next = S20;
            S15, S20: if (coin5) next = S5;  else if (coin10) next = S10; else next = S0;
            default:  next = S0;
        endcase
    end

    // 第三段：输出寄存器。看的是 next 而不是 state，所以输出和状态在同一个沿变化，不会晚一个周期
    always_ff @(posedge clk) begin
        if (rst) begin
            vend   <= 1'b0;
            change <= 1'b0;
        end else begin
            vend   <= (next == S15) || (next == S20);
            change <= (next == S20);
        end
    end
endmodule
