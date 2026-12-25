// 找错之二，改好的版本：低半边真的被取走了（out_ready 为 1），才能收下一个字节
module hunt2 (
    input  logic       clk,
    input  logic       rst,
    input  logic       in_valid,
    input  logic [7:0] in_data,
    output logic       in_ready,
    output logic       out_valid,
    output logic [3:0] out_data,
    input  logic       out_ready
);
    typedef enum logic [1:0] {EMPTY, HIGH, LOW} state_t;
    state_t     state;
    logic [7:0] hold;

    assign in_ready  = (state == EMPTY) || (state == LOW && out_ready);
    assign out_valid = (state != EMPTY);
    assign out_data  = (state == HIGH) ? hold[7:4] : hold[3:0];

    always_ff @(posedge clk) begin
        if (rst) begin
            state <= EMPTY;
            hold  <= 8'd0;
        end else begin
            case (state)
                EMPTY: if (in_valid) begin
                    hold  <= in_data;
                    state <= HIGH;
                end
                HIGH: if (out_ready) state <= LOW;
                LOW: if (out_ready) begin                       // 先确认低半边已经交出去
                    if (in_valid) begin
                        hold  <= in_data;
                        state <= HIGH;
                    end else begin
                        state <= EMPTY;
                    end
                end
                default: state <= EMPTY;
            endcase
        end
    end
endmodule
