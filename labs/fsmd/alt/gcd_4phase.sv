// 约定之三：互相等。start 拉高之后要一直举着，直到看见 done；done 也一直举着，直到看见 start 放下。
module gcd #(
    parameter int N = 16
) (
    input  logic         clk,
    input  logic         rst,
    input  logic         start,
    input  logic [N-1:0] a,
    input  logic [N-1:0] b,
    output logic         busy,
    output logic         done,
    output logic [N-1:0] g
);
    typedef enum logic [1:0] {IDLE, RUN, HOLD} state_t;
    state_t       state;
    logic [N-1:0] x, y;

    always_ff @(posedge clk) begin
        if (rst) begin
            state <= IDLE;
        end else begin
            case (state)
                IDLE: if (start) begin
                    x     <= a;
                    y     <= b;
                    state <= RUN;
                end
                RUN: begin
                    if (x == y || x == '0 || y == '0) state <= HOLD;
                    else if (x > y)                   x <= x - y;
                    else                              y <= y - x;
                end
                HOLD: if (!start) state <= IDLE;        // 对方看见了、放下了 start，这一次才算完
                default: state <= IDLE;
            endcase
        end
    end

    assign busy = (state != IDLE);
    assign done = (state == HOLD);
    assign g    = (x == '0) ? y : x;
endmodule
