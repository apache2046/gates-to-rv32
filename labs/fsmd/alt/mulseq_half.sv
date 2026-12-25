// 逐位乘法器的另一种数据通路：被乘数不动，累加和往右挪。加法器从 2N 位缩到 N 位，乘数和积的低半边共用一个寄存器。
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

    logic [N-1:0]         mcand;            // 被乘数，一直不动
    logic [N-1:0]         hi;               // 积的高半边
    logic [N-1:0]         lo;               // 起初装着乘数；乘数一位一位移走，积的低位一位一位移进来
    logic [$clog2(N)-1:0] cnt;
    logic [N:0]           sum;              // N 位加 N 位，留出进位

    assign sum = {1'b0, hi} + (lo[0] ? {1'b0, mcand} : '0);

    always_ff @(posedge clk) begin
        done <= 1'b0;
        if (rst) begin
            state <= IDLE;
        end else begin
            case (state)
                IDLE: if (start) begin
                    mcand <= a;
                    hi    <= '0;
                    lo    <= b;
                    cnt   <= '0;
                    state <= RUN;
                end
                RUN: begin
                    {hi, lo} <= {sum, lo[N-1:1]};           // 加完，整体右移一位
                    cnt      <= cnt + 1'b1;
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
    assign p    = {hi, lo};
endmodule
