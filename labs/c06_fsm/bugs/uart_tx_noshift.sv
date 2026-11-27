// 写错的版本：发完一个数据位之后忘了把移位寄存器右移
// （由 uart_tx.sv 改一处得到：shreg <= {1'b0, shreg[7:1]};  →  // shreg 没有右移）
// 串口发送器，8N1 格式：1 个起始位（0）、8 个数据位（低位先发）、1 个停止位（1）。
// 握手：ready 为 1 表示空闲；valid 和 ready 同为 1 的那一拍，data 被接收并开始发送。
module uart_tx #(
    parameter int CLKS_PER_BIT = 16        // 每一位持续多少个时钟周期 = 时钟频率 / 波特率
) (
    input  logic       clk,
    input  logic       rst,
    input  logic       valid,
    input  logic [7:0] data,
    output logic       ready,
    output logic       tx                  // 串行输出，空闲时保持 1
);
    localparam int CW = $clog2(CLKS_PER_BIT);

    typedef enum logic [1:0] {IDLE, START, DATA, STOP} state_t;

    state_t          state;
    logic [CW-1:0]   clk_cnt;              // 在一位之内数时钟
    logic [2:0]      bit_idx;              // 正在发第几个数据位
    logic [7:0]      shreg;                // 待发的数据，每发完一位右移一次
    logic            bit_done;             // 当前这一位的时间到了

    assign bit_done = (clk_cnt == CW'(CLKS_PER_BIT - 1));
    assign ready    = (state == IDLE);

    always_ff @(posedge clk) begin
        if (rst) begin
            state   <= IDLE;
            tx      <= 1'b1;
            clk_cnt <= '0;
            bit_idx <= 3'd0;
            shreg   <= 8'd0;
        end else begin
            // 默认：不在空闲状态就一直数时钟，数满一位清零
            clk_cnt <= (state == IDLE || bit_done) ? '0 : clk_cnt + 1'b1;

            case (state)
                IDLE: begin
                    tx <= 1'b1;
                    if (valid) begin
                        shreg <= data;
                        tx    <= 1'b0;                 // 起始位
                        state <= START;
                    end
                end
                START: if (bit_done) begin
                    tx      <= shreg[0];               // 第 0 个数据位
                    bit_idx <= 3'd0;
                    state   <= DATA;
                end
                DATA: if (bit_done) begin
                    // shreg 没有右移
                    if (bit_idx == 3'd7) begin
                        tx    <= 1'b1;                 // 停止位
                        state <= STOP;
                    end else begin
                        tx      <= shreg[1];           // 下一个数据位
                        bit_idx <= bit_idx + 3'd1;
                    end
                end
                STOP: if (bit_done) state <= IDLE;
                default: state <= IDLE;
            endcase
        end
    end
endmodule
