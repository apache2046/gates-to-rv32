// 报一句话：start 高一个周期，就把 "OK" 加换行一个字节一个字节地交出去；当时 plus5 为 1，则是 "OK+5"。
// 错误版本。和 say.sv 只差一个条件。
module say (
    input  logic       clk,
    input  logic       rst,
    input  logic       start,
    input  logic       plus5,
    output logic       busy,
    output logic       valid,
    output logic [7:0] data,
    input  logic       ready
);
    typedef enum logic {IDLE, SEND} state_t;

    state_t     state;
    logic [2:0] idx;
    logic       long_form;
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
                SEND: begin
                    idx <= idx + 3'd1;
                    if (last) state <= IDLE;
                end
                default: state <= IDLE;
            endcase
        end
    end

    logic unused;
    assign unused = &{1'b0, ready};
endmodule
