// 一个周期处理乘数的 K 位的乘法器：K 个加法器串在一起，N / K 个周期算完（K 要能整除 N）。
// K = 1 就是 mulseq.sv，K = N 时一个周期把竖式的所有行加完。端口的约定和 mulseq.sv 一样。
module mulk #(
    parameter int N = 16,
    parameter int K = 2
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
    localparam int STEPS = N / K;
    localparam int CW    = $clog2(STEPS + 1);

    typedef enum logic {IDLE, RUN} state_t;
    state_t state;

    logic [2*N-1:0] acc, mcand, sum;
    logic [N-1:0]   mplier;
    logic [CW-1:0]  cnt;

    always_comb begin
        sum = acc;
        for (int i = 0; i < K; i++) begin
            if (mplier[i]) sum = sum + (mcand << i);        // 竖式的一行，一共 K 行
        end
    end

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
                    acc    <= sum;
                    mcand  <= mcand << K;
                    mplier <= mplier >> K;
                    cnt    <= cnt + 1'b1;
                    if (cnt == CW'(STEPS - 1)) begin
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
