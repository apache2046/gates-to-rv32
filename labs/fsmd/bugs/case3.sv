// 案子三：整数平方根。有一处毛病，正文“三个案子”里追。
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
    logic [R-1:0]         rest;             // 到目前为止的余数
    logic [$clog2(R)-1:0] cnt;

    logic [R+2:0] shifted, diff;
    logic         fits;

    assign shifted = {1'b0, rest, rad[N-1:N-2]};        // 余数左移两位，接上下面两位
    assign diff    = shifted - {1'b0, root, 2'b01};     // 试着减 4·root + 1
    assign fits    = !diff[R+2];

    always_ff @(posedge clk) begin
        done <= 1'b0;
        if (rst) begin
            state <= IDLE;
        end else begin
            case (state)
                IDLE: if (start) begin
                    rest  <= '0;
                    root  <= '0;
                    rad   <= x;
                    cnt   <= '0;
                    state <= RUN;
                end
                RUN: begin
                    if (fits) rest <= diff[R-1:0];
                    else      rest <= shifted[R-1:0];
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
    assign rem  = {1'b0, rest};
endmodule
