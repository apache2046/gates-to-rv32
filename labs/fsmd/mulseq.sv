// 逐位乘法器：照着竖式，一个周期处理乘数的一位。N 位乘 N 位要 N 个周期，电路里只有一个加法器。
//   start 高一个周期：收下 a、b，开始算；busy 为 1 的时候再给 start 不理会
//   done  高一个周期：算完了，p 是积，一直保持到下一次 start
module mulseq #(
    parameter int N = 16
) (
    input  logic           clk,
    input  logic           rst,
    input  logic           start,
    input  logic [N-1:0]   a,
    input  logic [N-1:0]   b,
    output logic           busy,
    output logic           done,
    output logic [2*N-1:0] p
);
    typedef enum logic {IDLE, RUN} state_t;
    state_t state;

    logic [2*N-1:0]       acc;              // 加到现在的和
    logic [2*N-1:0]       mcand;            // 被乘数，每个周期左移一位
    logic [N-1:0]         mplier;           // 乘数，每个周期右移一位：只看它的最低位
    logic [$clog2(N)-1:0] cnt;              // 处理到第几位

    always_ff @(posedge clk) begin
        done <= 1'b0;
        if (rst) begin
            state <= IDLE;
        end else begin
            case (state)
                IDLE: if (start) begin
                    acc    <= '0;
                    mcand  <= {{N{1'b0}}, a};
                    mplier <= b;
                    cnt    <= '0;
                    state  <= RUN;
                end
                RUN: begin
                    if (mplier[0]) acc <= acc + mcand;      // 竖式的一行：这一位是 1 就加上
                    mcand  <= mcand << 1;
                    mplier <= mplier >> 1;
                    cnt    <= cnt + 1'b1;
                    if (cnt == $clog2(N)'(N - 1)) begin     // 正在处理的是最后一位
                        done  <= 1'b1;
                        state <= IDLE;
                    end
                end
                default: state <= IDLE;
            endcase
        end
    end

    assign busy = (state == RUN);
    assign p    = acc;
endmodule
