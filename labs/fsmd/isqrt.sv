// 整数平方根：root = √x 去掉小数，rem = x − root²。骨架和 divseq.sv 一样，一个周期求出根的一位。
//   N 位的被开方数，根有 N/2 位，要 N/2 个周期（N 必须是偶数）
//   start / busy / done 的约定也和 divseq.sv 一样
module isqrt #(
    parameter int N = 16
) (
    input  logic           clk,
    input  logic           rst,
    input  logic           start,
    input  logic [N-1:0]   x,
    output logic           busy,
    output logic           done,
    output logic [N/2-1:0] root,
    output logic [N/2:0]   rem              // 余数最大是 2·root，比根多一位
);
    localparam int R = N / 2;

    typedef enum logic {IDLE, RUN} state_t;
    state_t state;

    logic [N-1:0]         rad;              // 还没有处理的被开方数，每个周期从高位送走两位
    logic [$clog2(R)-1:0] cnt;

    logic [R+2:0] shifted, diff;
    logic         fits;

    assign shifted = {rem, rad[N-1:N-2]};               // 余数左移两位，接上下面两位
    assign diff    = shifted - {1'b0, root, 2'b01};     // 试着减 4·root + 1
    assign fits    = !diff[R+2];

    always_ff @(posedge clk) begin
        done <= 1'b0;
        if (rst) begin
            state <= IDLE;
        end else begin
            case (state)
                IDLE: if (start) begin
                    rem   <= '0;
                    root  <= '0;
                    rad   <= x;
                    cnt   <= '0;
                    state <= RUN;
                end
                RUN: begin
                    if (fits) rem <= diff[R:0];
                    else      rem <= shifted[R:0];
                    root <= {root[R-2:0], fits};
                    rad  <= rad << 2;
                    cnt  <= cnt + 1'b1;
                    if (cnt == $clog2(R)'(R - 1)) begin
                        done  <= 1'b1;
                        state <= IDLE;
                    end
                end
                default: state <= IDLE;
            endcase
        end
    end

    assign busy = (state == RUN);
endmodule
