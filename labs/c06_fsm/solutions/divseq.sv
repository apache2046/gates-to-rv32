// 多周期除法器（恢复余数法）：照着竖式，从被除数的最高位开始，一拍求出商的一位。N 位要 N 拍。
//   start 高一拍：收下 a、b，开始算 a ÷ b
//   done  高一拍：q 是商，r 是余数
// 除数为 0 时不会卡住：每一步都“够减”，商是全 1，余数等于被除数。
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
    typedef enum logic { IDLE, RUN } state_t;
    state_t state;

    logic [N:0]           rem;      // 当前的余数。比除数多一位，试减时才看得出够不够
    logic [N-1:0]         quo;      // 开始时装着被除数；每拍左移一位，空出来的最低位填这一拍的商
    logic [N-1:0]         dvsr;
    logic [$clog2(N)-1:0] cnt;

    logic [N:0] shifted;
    assign shifted = {rem[N-1:0], quo[N-1]};        // 余数左移一位，把被除数的下一位接进来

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
                    if (shifted >= {1'b0, dvsr}) begin      // 够减：减掉，这一位商 1
                        rem <= shifted - {1'b0, dvsr};
                        quo <= {quo[N-2:0], 1'b1};
                    end else begin                          // 不够减：余数不动，这一位商 0
                        rem <= shifted;
                        quo <= {quo[N-2:0], 1'b0};
                    end
                    cnt <= cnt + 1'b1;
                    if (cnt == $clog2(N)'(N - 1)) begin
                        state <= IDLE;
                        done  <= 1'b1;
                    end
                end
                default: state <= IDLE;
            endcase
        end
    end

    assign busy = (state == RUN);
    assign q    = quo;
    assign r    = rem[N-1:0];

    logic unused;
    assign unused = &{1'b0, rem[N]};
endmodule
