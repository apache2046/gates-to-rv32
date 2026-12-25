// 参考答案：带奇偶校验的串口接收器。比 uart_rx.sv 多一个状态 PAR、一只触发器 par_bad
module uart_rx_par #(
    parameter int CLKS_PER_BIT = 16,
    parameter int PARITY       = 0          // 0 没有，1 奇校验，2 偶校验
) (
    input  logic       clk,
    input  logic       rst,
    input  logic       rx,
    output logic       valid,
    output logic [7:0] data,
    input  logic       ready,
    output logic       frame_err,
    output logic       par_err,             // 高一个周期：校验位不对，这个字节丢弃
    output logic       overrun
);
    localparam int CW  = $clog2(CLKS_PER_BIT);
    localparam int MID = CLKS_PER_BIT / 2;                              // 一位的正中间
    localparam int GAP = (CLKS_PER_BIT < 32) ? 1 : CLKS_PER_BIT / 16;   // 三次采样之间隔 1/16 位

    typedef enum logic [2:0] {QUIET, IDLE, START, DATA, PAR, STOP} state_t;

    state_t        state;
    logic          rx_meta, rx_s;           // 两级同步器；后面只用 rx_s
    logic [CW-1:0] cnt;                     // 这个周期是这一位里的第几个，从 0 数起
    logic [2:0]    bit_idx;                 // 正在收第几个数据位
    logic [7:0]    shreg;
    logic [1:0]    smp;                     // 前两次采到的值
    logic          look, decide, vote, bit_end;
    logic          par_bad;                 // 校验不对，等停止位也看过了再报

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
            par_bad   <= 1'b0;
            valid     <= 1'b0;
            data      <= 8'd0;
            frame_err <= 1'b0;
            par_err   <= 1'b0;
            overrun   <= 1'b0;
        end else begin
            frame_err <= 1'b0;
            par_err   <= 1'b0;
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
                        if (bit_idx == 3'd7) begin
                            par_bad <= 1'b0;
                            if (PARITY == 0) state <= STOP;
                            else             state <= PAR;
                        end
                    end
                end

                PAR: begin
                    // 九位异或起来：1 的个数是奇数得 1，是偶数得 0
                    if (decide)  par_bad <= (^{shreg, vote}) != (PARITY == 1);
                    if (bit_end) state   <= STOP;
                end

                STOP: if (decide) begin                     // 不等停止位走完，马上去等下一个下降沿
                    if (!vote) begin
                        frame_err <= 1'b1;
                        state     <= QUIET;
                    end else if (par_bad) begin
                        par_err <= 1'b1;
                        state   <= IDLE;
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
