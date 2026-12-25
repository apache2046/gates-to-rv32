// 串口接收器，8N1。每一位占 CLKS_PER_BIT 个时钟周期（= 时钟频率 ÷ 波特率，四舍五入）。
//   最小是 4；接真实的线要不小于 8，再小就容不下两边速率的偏差，只适合仿真
//   rx         串行线，可以直接接芯片引脚：里面先过两级同步器
//   valid      为 1 时，data 是一个收好的字节；一直等到 ready 也为 1 的那个时钟沿才放下
//   frame_err  高一个周期：停止位不是 1，这个字节丢弃（波特率不对，或者线断了、被一直拉低）
//   overrun    高一个周期：又收好一个字节，可是上一个还没有人取走，新来的这个丢弃
// 线上的字节不会等人：后面的电路要在一帧的时间里取走，做不到就接一个 FIFO。
module uart_rx #(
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

                STOP: if (decide) begin                     // 不等停止位走完，马上去等下一个下降沿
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
