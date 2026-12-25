// 自动售货机，三段式。
// 错误版本。和 alt/vending_three.sv 只差第三段里的一个词。
module vending (
    input  logic clk,
    input  logic rst,
    input  logic coin5,
    input  logic coin10,
    output logic vend,
    output logic change
);
    typedef enum logic [2:0] {S0, S5, S10, S15, S20} state_t;
    state_t state, next;

    always_ff @(posedge clk) begin
        if (rst) state <= S0;
        else     state <= next;
    end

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

    always_ff @(posedge clk) begin
        if (rst) begin
            vend   <= 1'b0;
            change <= 1'b0;
        end else begin
            vend   <= (state == S15) || (state == S20);
            change <= (state == S20);
        end
    end
endmodule
