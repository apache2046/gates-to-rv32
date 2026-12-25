// 参考答案：有符号的逐位乘法器。和无符号的只差两处：被乘数做符号扩展；最后一行不是加，是减。
module smul #(
    parameter int N = 16
) (
    input  logic                  clk,
    input  logic                  rst,
    input  logic                  start,
    input  logic signed [N-1:0]   a,
    input  logic signed [N-1:0]   b,
    output logic                  busy,
    output logic                  done,
    output logic signed [2*N-1:0] p
);
    typedef enum logic {IDLE, RUN} state_t;
    state_t state;

    logic [2*N-1:0]       acc, mcand;
    logic [N-1:0]         mplier;
    logic [$clog2(N)-1:0] cnt;
    logic                 last;

    assign last = (cnt == $clog2(N)'(N - 1));

    always_ff @(posedge clk) begin
        done <= 1'b0;
        if (rst) begin
            state <= IDLE;
        end else begin
            case (state)
                IDLE: if (start) begin
                    acc    <= '0;
                    mcand  <= {{N{a[N-1]}}, a};             // 符号扩展：高半边全填符号位
                    mplier <= b;
                    cnt    <= '0;
                    state  <= RUN;
                end
                RUN: begin
                    if (mplier[0]) begin
                        if (last) acc <= acc - mcand;       // 最高位的权重是负的
                        else      acc <= acc + mcand;
                    end
                    mcand  <= mcand << 1;
                    mplier <= mplier >> 1;
                    cnt    <= cnt + 1'b1;
                    if (last) begin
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
