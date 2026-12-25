// 自动售货机：一瓶 1.5 元（15 角），只收 5 角和 1 元的硬币。
// 错误版本。和 vending.sv 只差出货的那两个状态。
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
            S0: begin
                if (coin5)       next = S5;
                else if (coin10) next = S10;
            end
            S5: begin
                if (coin5)       next = S10;
                else if (coin10) next = S15;
            end
            S10: begin
                if (coin5)       next = S15;
                else if (coin10) next = S20;
            end
            S15, S20:            next = S0;     // 出完货，回到起点
            default:             next = S0;
        endcase
    end

    assign vend   = (state == S15) || (state == S20);
    assign change = (state == S20);
endmodule
