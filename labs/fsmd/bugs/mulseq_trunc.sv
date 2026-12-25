// 页面上“找第一个错”用的错误版本：逐位乘法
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
                    mcand  <= {{N{1'b0}}, mcand[N-2:0], 1'b0};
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
