// 找错之三。一份串口接收器，和正文里的 uart_rx.sv 几乎一样，有一处毛病。
//
// 现象：对方一个字节一个字节慢慢发，全对；对方一口气连着发，开头几个对，后面突然全错。
//       对方的时钟只快了千分之五，远在接收器能容忍的 5% 以内。
// 找出原因，改好它。先不要去和 uart_rx.sv 逐行对照，用波形追一遍：第一个收错的字节，是在哪里采的样？
// 检查：make grade-hunt3
module hunt3 #(
    parameter int CLKS_PER_BIT = 16
) (
    input  logic       clk,
    input  logic       rst,
    input  logic       rx,
    output logic       valid,
    output logic [7:0] data,
    input  logic       ready,
    output logic       frame_err,
    output logic       overrun
);
    localparam int CW  = $clog2(CLKS_PER_BIT);
    localparam int MID = CLKS_PER_BIT / 2;                              // 一位的正中间
    localparam int GAP = (CLKS_PER_BIT < 32) ? 1 : CLKS_PER_BIT / 16;   // 三次采样之间隔 1/16 位

    typedef enum logic [2:0] {QUIET, IDLE, START, DATA, STOP} state_t;

    state_t        state;
    logic          rx_meta, rx_s;           // 两级同步器；后面只用 rx_s
    logic [CW-1:0] cnt;                     // 这个周期是这一位里的第几个，从 0 数起
    logic [2:0]    bit_idx;                 // 正在收第几个数据位
    logic [7:0]    shreg;
    logic [1:0]    smp;                     // 前两次采到的值
    logic          look, decide, vote, bit_end;

    always_ff @(posedge clk) begin
        if (rst) {rx_s, rx_meta} <= 2'b00;
        else     {rx_s, rx_meta} <= {rx_meta, rx};
    end

    assign look    = (cnt == CW'(MID - GAP)) || (cnt == CW'(MID));      // 第一次、第二次采样
    assign decide  = (cnt == CW'(MID + GAP));                           // 第三次采样，当场表决
    assign vote    = (smp[1] && smp[0]) || (smp[1] && rx_s) || (smp[0] && rx_s);
    assign bit_end = (cnt == CW'(CLKS_PER_BIT - 1));

    always_ff @(posedge clk) begin
        if (rst) begin
            state     <= QUIET;
            cnt       <= '0;
            bit_idx   <= 3'd0;
            shreg     <= 8'd0;
            smp       <= 2'b11;
            valid     <= 1'b0;
            data      <= 8'd0;
            frame_err <= 1'b0;
            overrun   <= 1'b0;
        end else begin
            frame_err <= 1'b0;
            overrun   <= 1'b0;
            if (valid && ready) valid <= 1'b0;              // 交出去了
            cnt <= bit_end ? '0 : cnt + 1'b1;
            if (look) smp <= {smp[0], rx_s};

            case (state)
                QUIET: if (rx_s) state <= IDLE;             // 先等线回到高电平，才谈得上下降沿

                IDLE: begin
                    cnt <= '0;
                    if (!rx_s) begin                        // 这个周期就是起始位的第 0 个
                        cnt   <= CW'(1);
                        state <= START;
                    end
                end

                START: begin
                    if (decide && vote) state <= IDLE;      // 到了中间又变回 1：只是一个毛刺
                    else if (bit_end)   state <= DATA;
                end

                DATA: begin
                    if (decide) shreg <= {vote, shreg[7:1]};        // 低位先到，从高位移进来
                    if (bit_end) begin
                        bit_idx <= bit_idx + 3'd1;
                        if (bit_idx == 3'd7) state <= STOP;
                    end
                end

                STOP: if (bit_end) begin                    // 停止位走完了，这一帧结束
                    if (!vote) begin
                        frame_err <= 1'b1;
                        state     <= QUIET;
                    end else begin
                        state <= IDLE;
                        if (valid && !ready) begin
                            overrun <= 1'b1;
                        end else begin
                            data  <= shreg;
                            valid <= 1'b1;
                        end
                    end
                end

                default: state <= QUIET;
            endcase
        end
    end
endmodule
