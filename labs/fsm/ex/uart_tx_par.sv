// 练习：带奇偶校验的串口发送器。
//   PARITY = 0：没有校验位，和 uart_tx 完全一样（一帧 10 位）
//   PARITY = 1：奇校验。最后一个数据位之后、停止位之前多发一位，使 8 个数据位和它里面 1 的总数是奇数
//   PARITY = 2：偶校验。同上，使 1 的总数是偶数
// 握手、分频、背靠背（停止位的最后一个周期 ready 就为 1）都和 uart_tx 一样。
//
// 下面是 uart_tx.sv 的原样。提醒：发到校验位的时候，shreg 已经移空了。
module uart_tx_par #(
    parameter int CLKS_PER_BIT = 16,
    parameter int PARITY       = 0
) (
    input  logic       clk,
    input  logic       rst,
    input  logic       valid,
    input  logic [7:0] data,
    output logic       ready,
    output logic       tx
);
    localparam int CW = $clog2(CLKS_PER_BIT);

    typedef enum logic [2:0] {IDLE, START, DATA, STOP} state_t;

    state_t        state;
    logic [CW-1:0] clk_cnt;
    logic [2:0]    bit_idx;
    logic [7:0]    shreg;
    logic          bit_done;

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
            clk_cnt <= (state == IDLE || bit_done) ? '0 : clk_cnt + 1'b1;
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
                tx    <= 1'b0;
                state <= START;
            end
        end
    end

    logic unused;
    assign unused = PARITY[0];          // 用上 PARITY 之后把这两行删掉
endmodule
