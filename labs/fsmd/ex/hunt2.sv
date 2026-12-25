// 找错之二。把一个字节拆成两个 4 位送出去，先送高半边，再送低半边。
// 两头都是 valid / ready：两个都为 1 的那个时钟沿，东西就交过去了。
//
// 现象：接收的一方一直有空的时候，几百个字节全对；接收的一方偶尔忙一下，就会少一个半字节，后面全部错位。
// 找出原因，改好它。改完之后，接收的一方一直有空时，仍然要能两个周期送完一个字节，中间不许空。
// 检查：make grade-hunt2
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

    assign in_ready  = (state == EMPTY) || (state == LOW);      // 正在送低半边，可以收下一个了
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
                LOW: begin
                    if (in_valid) begin                         // 下一个字节已经来了，直接接上
                        hold  <= in_data;
                        state <= HIGH;
                    end else if (out_ready) begin
                        state <= EMPTY;
                    end
                end
                default: state <= EMPTY;
            endcase
        end
    end
endmodule
