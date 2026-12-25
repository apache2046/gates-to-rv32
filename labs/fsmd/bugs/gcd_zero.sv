// 最大公约数的第一版：完全照着 C 代码翻译，只在两个数相等时停下来。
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
    typedef enum logic {IDLE, RUN} state_t;
    state_t       state;
    logic [N-1:0] x, y;

    always_ff @(posedge clk) begin
        done <= 1'b0;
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
                    if (x == y) begin
                        done  <= 1'b1;
                        state <= IDLE;
                    end else if (x > y) begin
                        x <= x - y;
                    end else begin
                        y <= y - x;
                    end
                end
                default: state <= IDLE;
            endcase
        end
    end

    assign busy = (state == RUN);
    assign g    = x;
endmodule
