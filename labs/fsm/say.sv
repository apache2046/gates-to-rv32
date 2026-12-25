// 报一句话：start 高一个周期，就把 "OK" 加换行一个字节一个字节地交出去；当时 plus5 为 1，则是 "OK+5"。
//   它只管“下一个该交哪个字”。一个字节怎样变成线上的 10 位，是发送器的事。
module say (
    input  logic       clk,
    input  logic       rst,
    input  logic       start,
    input  logic       plus5,
    output logic       busy,
    output logic       valid,           // 接 uart_tx 的 valid / data / ready
    output logic [7:0] data,
    input  logic       ready
);
    typedef enum logic {IDLE, SEND} state_t;

    state_t     state;
    logic [2:0] idx;                    // 正在交第几个字
    logic       long_form;              // 这一句是长的（OK+5）
    logic       last;

    always_comb begin
        case (idx)
            3'd0:    data = "O";
            3'd1:    data = "K";
            3'd2:    data = long_form ? "+" : "\n";
            3'd3:    data = "5";
            default: data = "\n";
        endcase
    end

    assign last  = long_form ? (idx == 3'd4) : (idx == 3'd2);
    assign valid = (state == SEND);
    assign busy  = (state != IDLE);

    always_ff @(posedge clk) begin
        if (rst) begin
            state     <= IDLE;
            idx       <= 3'd0;
            long_form <= 1'b0;
        end else begin
            case (state)
                IDLE: if (start) begin
                    long_form <= plus5;
                    idx       <= 3'd0;
                    state     <= SEND;
                end
                SEND: if (ready) begin              // 这个字节被收下了，才换下一个
                    idx <= idx + 3'd1;
                    if (last) state <= IDLE;
                end
                default: state <= IDLE;
            endcase
        end
    end
endmodule
