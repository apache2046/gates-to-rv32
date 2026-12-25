// 串口发送器，8N1。状态机和 labs/fsm/uart_tx.sv 相同，只换了数时间的办法：
//   那边一位占几个时钟周期是参数，综合时就定死了；16550 的波特率要能由软件改，所以这里不数时钟，数 tick。
//   tick 每 1/16 位来一次（由分频器产生），一位固定是 16 个 tick。
// ready 只在 tick 的那个周期可能为 1，所以每一帧都从 tick 上开始，每一位都是整整 16 个 tick。
module uart16_tx (
    input  logic       clk,
    input  logic       rst,
    input  logic       tick,
    input  logic       valid,
    input  logic [7:0] data,
    output logic       ready,
    output logic       busy,              // 正在发一帧
    output logic       tx
);
    typedef enum logic [1:0] {IDLE, START, DATA, STOP} state_t;

    state_t     state;
    logic [3:0] cnt;                      // 这一位已经过了几个 tick
    logic [2:0] bit_idx;
    logic [7:0] shreg;
    logic       bit_done;

    assign bit_done = tick && (cnt == 4'd15);
    assign ready    = tick && (state == IDLE || (state == STOP && cnt == 4'd15));
    assign busy     = (state != IDLE);

    always_ff @(posedge clk) begin
        if (rst) begin
            state   <= IDLE;
            tx      <= 1'b1;
            cnt     <= 4'd0;
            bit_idx <= 3'd0;
            shreg   <= 8'd0;
        end else begin
            if (tick) cnt <= (state == IDLE) ? 4'd0 : cnt + 4'd1;       // 数到 15 自己回到 0

            if (bit_done) begin
                case (state)
                    START: begin
                        tx      <= shreg[0];
                        bit_idx <= 3'd0;
                        state   <= DATA;
                    end
                    DATA: begin
                        shreg   <= {1'b0, shreg[7:1]};
                        bit_idx <= bit_idx + 3'd1;
                        if (bit_idx == 3'd7) begin
                            tx    <= 1'b1;
                            state <= STOP;
                        end else begin
                            tx    <= shreg[1];
                        end
                    end
                    STOP:    state <= IDLE;
                    default: state <= IDLE;
                endcase
            end

            if (valid && ready) begin
                shreg <= data;
                tx    <= 1'b0;                                          // 起始位
                cnt   <= 4'd0;
                state <= START;
            end
        end
    end
endmodule
