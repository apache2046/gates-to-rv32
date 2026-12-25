// 自动售货机，一段式：状态和输出都在同一个 always_ff 里更新。
// “出货”不再是一个状态，而是走回 S0 的路上顺手做的一件事，所以只剩三个状态。
module vending (
    input  logic clk,
    input  logic rst,
    input  logic coin5,
    input  logic coin10,
    output logic vend,
    output logic change
);
    typedef enum logic [1:0] {S0, S5, S10} state_t;     // 机器此刻欠顾客多少角
    state_t state;

    always_ff @(posedge clk) begin
        if (rst) begin
            state  <= S0;
            vend   <= 1'b0;
            change <= 1'b0;
        end else begin
            vend   <= 1'b0;                 // 默认不出货、不找零；下面需要时再改成 1
            change <= 1'b0;
            case (state)
                S0: begin
                    if (coin5)       state <= S5;
                    else if (coin10) state <= S10;
                end
                S5: begin
                    if (coin5)       state <= S10;
                    else if (coin10) begin
                        state  <= S0;
                        vend   <= 1'b1;
                    end
                end
                S10: begin
                    if (coin5) begin
                        state  <= S0;
                        vend   <= 1'b1;
                    end else if (coin10) begin
                        state  <= S0;
                        vend   <= 1'b1;
                        change <= 1'b1;
                    end
                end
                default: state <= S0;
            endcase
        end
    end
endmodule
