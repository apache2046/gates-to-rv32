// 参考答案：数 1 的个数，一个周期看一位，剩下的全是 0 就提前结束
module popcount #(
    parameter int N = 16
) (
    input  logic                 clk,
    input  logic                 rst,
    input  logic                 start,
    input  logic [N-1:0]         x,
    output logic                 busy,
    output logic                 done,
    output logic [$clog2(N+1)-1:0] cnt
);
    localparam int CW = $clog2(N + 1);

    typedef enum logic {IDLE, RUN} state_t;
    state_t       state;
    logic [N-1:0] sh;                       // 还没有看过的位

    always_ff @(posedge clk) begin
        done <= 1'b0;
        if (rst) begin
            state <= IDLE;
            cnt   <= '0;
        end else begin
            case (state)
                IDLE: if (start) begin
                    sh    <= x;
                    cnt   <= '0;
                    state <= RUN;
                end
                RUN: begin
                    if (sh == '0) begin
                        done  <= 1'b1;
                        state <= IDLE;
                    end else begin
                        sh  <= sh >> 1;
                        cnt <= cnt + CW'(sh[0]);
                    end
                end
                default: state <= IDLE;
            endcase
        end
    end

    assign busy = (state == RUN);
endmodule
