// 多周期乘法器：照着竖式，一拍处理乘数的一位。N 位乘 N 位要 N 拍，硬件只有一个加法器。
//   start 高一拍：把 a、b 收下，开始算
//   busy  为 1  ：正在算，这时再给 start 不理会
//   done  高一拍：算完了，p 是积（之后一直保持，直到下一次 start）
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
    typedef enum logic { IDLE, RUN } state_t;
    state_t state;

    // 数据通路的三个寄存器，外加一个数拍子的计数器
    logic [2*N-1:0]         acc;        // 累加到现在的和
    logic [2*N-1:0]         mcand;      // 被乘数，每拍左移一位
    logic [N-1:0]           mplier;     // 乘数，每拍右移一位：只看它的最低位
    logic [$clog2(N)-1:0]   cnt;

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
                    if (cnt == $clog2(N)'(N - 1)) begin     // 最后一位处理完了
                        state <= IDLE;
                        done  <= 1'b1;
                    end
                end
                default: state <= IDLE;
            endcase
        end
    end

    assign busy = (state == RUN);
    assign p    = acc;
endmodule
