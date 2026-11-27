// 练习 6.2 参考答案：串口接收器，8N1
module uart_rx #(
    parameter int CLKS_PER_BIT = 16
) (
    input  logic       clk,
    input  logic       rst,
    input  logic       rx,
    output logic       valid,
    output logic [7:0] data
);
    localparam int CW = $clog2(CLKS_PER_BIT);

    typedef enum logic [1:0] {IDLE, START, DATA, STOP} state_t;

    state_t        state;
    logic [CW-1:0] clk_cnt;
    logic [2:0]    bit_idx;
    logic          rx_meta, rx_s;          // 两级同步器

    always_ff @(posedge clk) begin
        rx_meta <= rx;
        rx_s    <= rx_meta;
    end

    always_ff @(posedge clk) begin
        if (rst) begin
            state   <= IDLE;
            clk_cnt <= '0;
            bit_idx <= 3'd0;
            valid   <= 1'b0;
            data    <= 8'd0;
        end else begin
            valid <= 1'b0;
            case (state)
                IDLE: begin
                    clk_cnt <= '0;
                    if (rx_s == 1'b0) state <= START;
                end
                START: begin                                   // 走到起始位的正中间
                    if (clk_cnt == CW'(CLKS_PER_BIT / 2 - 1)) begin
                        clk_cnt <= '0;
                        bit_idx <= 3'd0;
                        if (rx_s == 1'b0) state <= DATA;
                        else              state <= IDLE;       // 只是个毛刺就回去
                    end else begin
                        clk_cnt <= clk_cnt + 1'b1;
                    end
                end
                DATA: begin                                    // 每隔一位的时间采一次
                    if (clk_cnt == CW'(CLKS_PER_BIT - 1)) begin
                        clk_cnt <= '0;
                        data    <= {rx_s, data[7:1]};          // 低位先到：从高位移进来
                        bit_idx <= bit_idx + 3'd1;
                        if (bit_idx == 3'd7) state <= STOP;
                    end else begin
                        clk_cnt <= clk_cnt + 1'b1;
                    end
                end
                STOP: begin
                    if (clk_cnt == CW'(CLKS_PER_BIT - 1)) begin
                        clk_cnt <= '0;
                        valid   <= rx_s;                       // 停止位必须是 1，否则丢弃
                        state   <= IDLE;
                    end else begin
                        clk_cnt <= clk_cnt + 1'b1;
                    end
                end
                default: state <= IDLE;
            endcase
        end
    end
endmodule
