// 串口发送器，8N1 格式：1 个起始位（0）、8 个数据位（低位先发）、1 个停止位（1）。
//
//   字节这一侧是 valid / ready：两个都为 1 的那个时钟沿，data 被收下，之后它再变也没有关系。
//   ready 在空闲时为 1，在停止位的最后一个周期也为 1。所以只要 valid 一直不断，帧和帧就紧挨着，
//   每个字节正好占 10 × CLKS_PER_BIT 个周期。
//   线这一侧只有 tx：空闲时为 1。它直接来自一只触发器，没有毛刺。
module uart_tx #(
    parameter int CLKS_PER_BIT = 16        // 每一位占多少个时钟周期 = 时钟频率 ÷ 波特率，四舍五入；不小于 2
) (
    input  logic       clk,
    input  logic       rst,
    input  logic       valid,
    input  logic [7:0] data,
    output logic       ready,
    output logic       tx
);
    localparam int CW = $clog2(CLKS_PER_BIT);          // 数到 CLKS_PER_BIT − 1 需要几位

    typedef enum logic [1:0] {IDLE, START, DATA, STOP} state_t;

    state_t        state;
    logic [CW-1:0] clk_cnt;                // 这一位已经过了几个周期
    logic [2:0]    bit_idx;                // 正在发第几个数据位
    logic [7:0]    shreg;                  // 还没发完的数据，下一个要发的位总在最低位
    logic          bit_done;               // 这一位的最后一个周期

    assign bit_done = (clk_cnt == CW'(CLKS_PER_BIT - 1));
    assign ready    = (state == IDLE) || (state == STOP && bit_done);

    always_ff @(posedge clk) begin
        if (rst) begin
            state   <= IDLE;
            tx      <= 1'b1;
            clk_cnt <= '0;
            bit_idx <= 3'd0;
            shreg   <= 8'd0;
        end else begin
            // 数时钟：空闲时停在 0，其余时候数满一位就从头数
            clk_cnt <= (state == IDLE || bit_done) ? '0 : clk_cnt + 1'b1;

            // 一位的时间到了，才往下走一步
            if (bit_done) begin
                case (state)
                    START: begin
                        tx      <= shreg[0];           // 第 0 个数据位
                        bit_idx <= 3'd0;
                        state   <= DATA;
                    end
                    DATA: begin
                        shreg   <= {1'b0, shreg[7:1]};
                        bit_idx <= bit_idx + 3'd1;
                        if (bit_idx == 3'd7) begin
                            tx    <= 1'b1;             // 停止位
                            state <= STOP;
                        end else begin
                            tx    <= shreg[1];         // 右移之后的最低位，就是下一个数据位
                        end
                    end
                    STOP:    state <= IDLE;
                    default: state <= IDLE;
                endcase
            end

            // 收下一个新字节。写在最后：同一个沿上，后写的赋值盖过先写的，STOP 就不回 IDLE 而是直接接下一帧
            if (valid && ready) begin
                shreg <= data;
                tx    <= 1'b0;                         // 起始位
                state <= START;
            end
        end
    end
endmodule
