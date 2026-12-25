// 练习：把逐位乘法器改成有符号的。a、b、p 都是补码。
// 下面是 mulseq.sv 的原样，只换了模块名和端口的类型：两个数都不是负数时，它已经是对的。
//
// 要改的只有两处，都在数据通路里：
//   1. 被乘数是负数时，怎样把它扩展到 2N 位？
//   2. 补码的最高位，权重是多少？竖式的最后一行该怎么办？
//
// 检查：python3 tools/grade.py fsmd smul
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
                    if (mplier[0]) acc <= acc + mcand;
                    mcand  <= mcand << 1;
                    mplier <= mplier >> 1;
                    cnt    <= cnt + 1'b1;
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
    assign p    = acc;
endmodule
