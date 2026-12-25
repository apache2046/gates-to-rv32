// 参考答案：带退币键的售货机。比 vending.sv 多两个状态 R5、R10
module refund (
    input  logic clk,
    input  logic rst,
    input  logic coin5,
    input  logic coin10,
    input  logic cancel,
    output logic vend,
    output logic change,
    output logic refund5,
    output logic refund10
);
    typedef enum logic [2:0] {S0, S5, S10, S15, S20, R5, R10} state_t;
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
                else if (cancel) next = R5;
            end
            S10: begin
                if (coin5)       next = S15;
                else if (coin10) next = S20;
                else if (cancel) next = R10;
            end
            S15, S20, R5, R10: begin        // 这四个状态里账都已经清零
                if (coin5)       next = S5;
                else if (coin10) next = S10;
                else             next = S0;
            end
            default:             next = S0;
        endcase
    end

    assign vend     = (state == S15) || (state == S20);
    assign change   = (state == S20);
    assign refund5  = (state == R5);
    assign refund10 = (state == R10);
endmodule
