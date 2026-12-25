// 串口接收器，8N1。状态机和 labs/fsmd/uart_rx.sv 相同，但是数 tick（每 1/16 位一次），不数时钟。
//   一位分成 16 份，在第 7、8、9 份各采一次，三次表决。
//   got        高一个周期：收完一帧，data、frame_err、brk 有效
//   frame_err  停止位不是 1
//   brk        整整一帧都是 0：对方在发“中断”（break），或者线断了
module uart16_rx (
    input  logic       clk,
    input  logic       rst,
    input  logic       tick,
    input  logic       rx,                // 可以直接接引脚：里面先过两级同步器
    output logic       got,
    output logic [7:0] data,
    output logic       frame_err,
    output logic       brk
);
    typedef enum logic [2:0] {QUIET, IDLE, START, DATA, STOP} state_t;

    state_t     state;
    logic       rx_meta, rx_s;
    logic [3:0] cnt;
    logic [2:0] bit_idx;
    logic [7:0] shreg;
    logic [1:0] smp;
    logic       vote;

    always_ff @(posedge clk) begin
        if (rst) {rx_s, rx_meta} <= 2'b11;
        else     {rx_s, rx_meta} <= {rx_meta, rx};
    end
    assign vote = (smp[1] && smp[0]) || (smp[1] && rx_s) || (smp[0] && rx_s);

    always_ff @(posedge clk) begin
        got <= 1'b0;
        if (rst) begin
            state     <= QUIET;
            cnt       <= 4'd0;
            bit_idx   <= 3'd0;
            shreg     <= 8'd0;
            smp       <= 2'b11;
            data      <= 8'd0;
            frame_err <= 1'b0;
            brk       <= 1'b0;
        end else if (tick) begin
            cnt <= cnt + 4'd1;
            if (cnt == 4'd7 || cnt == 4'd8) smp <= {smp[0], rx_s};
            case (state)
                QUIET: if (rx_s) state <= IDLE;                       // 线上先要回到高电平
                IDLE: begin
                    cnt <= 4'd1;
                    if (!rx_s) state <= START;                        // 这个 tick 就是起始位的第 0 份
                end
                START: begin
                    if (cnt == 4'd9 && vote) state <= IDLE;           // 到了中间又变回 1：只是一个毛刺
                    else if (cnt == 4'd15)   state <= DATA;
                end
                DATA: begin
                    if (cnt == 4'd9) shreg <= {vote, shreg[7:1]};
                    if (cnt == 4'd15) begin
                        bit_idx <= bit_idx + 3'd1;
                        if (bit_idx == 3'd7) state <= STOP;
                    end
                end
                STOP: if (cnt == 4'd9) begin                          // 不等停止位走完，马上去等下一个下降沿
                    got       <= 1'b1;
                    data      <= shreg;
                    frame_err <= !vote;
                    brk       <= !vote && (shreg == 8'd0);
                    if (vote) state <= IDLE;
                    else      state <= QUIET;
                end
                default: state <= QUIET;
            endcase
        end
    end
endmodule
