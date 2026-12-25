// 约定之二：done 不是一个周期的脉冲，算完之后一直为 1，直到收下一次 start。别的和 gcd_one.sv 一样。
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
        if (rst) begin
            state <= IDLE;
            done  <= 1'b0;
        end else begin
            case (state)
                IDLE: if (start) begin
                    x     <= a;
                    y     <= b;
                    done  <= 1'b0;                      // 新的一次开始了，才把旧的 done 放下
                    state <= RUN;
                end
                RUN: begin
                    if (x == y || x == '0 || y == '0) begin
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
    assign g    = (x == '0) ? y : x;
endmodule
