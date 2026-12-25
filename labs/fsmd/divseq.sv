// 逐位除法器（恢复余数法）：照着竖式，从被除数的最高位开始，一个周期求出商的一位。N 位要 N 个周期。
//   start 高一个周期：收下 a、b，开始算 a ÷ b；busy 为 1 的时候再给 start 不理会
//   done  高一个周期：q 是商，r 是余数，一直保持到下一次 start
// 除数是 0 时不会卡住：每一步都“够减”，商是全 1，余数等于被除数。
module divseq #(
    parameter int N = 16
) (
    input  logic         clk,
    input  logic         rst,
    input  logic         start,
    input  logic [N-1:0] a,
    input  logic [N-1:0] b,
    output logic         busy,
    output logic         done,
    output logic [N-1:0] q,
    output logic [N-1:0] r
);
    typedef enum logic {IDLE, RUN} state_t;
    state_t state;

    logic [N-1:0]         rem;              // 到目前为止的余数
    logic [N-1:0]         quo;              // 起初装着被除数；高位送走一位，低位填进一位商
    logic [N-1:0]         dvsr;             // 除数，一直不动
    logic [$clog2(N)-1:0] cnt;

    logic [N:0] shifted, diff;              // 多一位：减出来是负数时，最高位是 1
    logic       fits;

    assign shifted = {rem, quo[N-1]};       // 余数左移一位，把被除数的下一位接在后面
    assign diff    = shifted - {1'b0, dvsr};
    assign fits    = !diff[N];              // 够减

    always_ff @(posedge clk) begin
        done <= 1'b0;
        if (rst) begin
            state <= IDLE;
        end else begin
            case (state)
                IDLE: if (start) begin
                    rem   <= '0;
                    quo   <= a;
                    dvsr  <= b;
                    cnt   <= '0;
                    state <= RUN;
                end
                RUN: begin
                    if (fits) rem <= diff[N-1:0];           // 够减：换成减完的
                    else      rem <= shifted[N-1:0];        // 不够减：还是没减的那个
                    quo <= {quo[N-2:0], fits};              // 够减商 1，不够减商 0
                    cnt <= cnt + 1'b1;
                    if (cnt == $clog2(N)'(N - 1)) begin
                        done  <= 1'b1;
                        state <= IDLE;
                    end
                end
                default: state <= IDLE;
            endcase
        end
    end

    assign busy = (state == RUN);
    assign q    = quo;
    assign r    = rem;
endmodule
