// 16550 串口：寄存器的样子和 PC 上的那块老芯片一样，所以 Linux 的 8250 驱动、各种现成的程序都认得它。
// 寄存器每个占一个字节（用 lb / sb 访问），LCR 的最高位 DLAB 决定 0、1 号露出哪一面：
//   偏移  DLAB = 0                         DLAB = 1
//   0     读 RBR 收到的字节 / 写 THR 要发的    DLL  分频系数低 8 位
//   1     IER  允许哪些中断                   DLM  分频系数高 8 位
//   2     读 IIR 中断的原因 / 写 FCR 设置 FIFO
//   3     LCR  帧格式、break、DLAB            4  MCR  控制线、回环        5  LSR  线路状态
//   6     MSR  对方的控制线                    7  SCR  随便存一个字节
// 波特率 = 时钟频率 ÷ (16 × 分频系数)。
// 和真芯片的差别：帧格式只有 8N1（LCR 的低位能读能写，不起作用）；没有调制解调器那几根线，MSR 固定说“对方在线”。
module uart16550 #(
    parameter logic [15:0] DIV_RESET = 16'd1        // 复位后的分频系数；1 是最快的，仿真用
) (
    input  logic        clk,
    input  logic        rst,
    // APB
    input  logic        psel,
    input  logic        penable,
    input  logic        pwrite,
    input  logic [31:0] paddr,
    input  logic [31:0] pwdata,
    input  logic [3:0]  pstrb,
    output logic [31:0] prdata,
    output logic        pready,
    output logic        pslverr,
    // 引脚与中断
    input  logic        rx,
    output logic        tx,
    output logic        irq
);
    // ── APB：每个寄存器一个字节，四个寄存器并排占满一个 32 位的字；地址的低两位说这次要的是哪一个 ──
    logic       done, wr, rd;
    logic [2:0] a;
    logic [7:0] wdata;
    assign pready  = 1'b1;
    assign pslverr = 1'b0;
    assign done    = psel && penable && (paddr[11:3] == 9'd0);
    assign a       = paddr[2:0];
    assign wdata   = pwdata[8*paddr[1:0] +: 8];
    assign wr      = done && pwrite && pstrb[paddr[1:0]];
    assign rd      = done && !pwrite;

    // ── 能存东西的寄存器 ──
    logic [15:0] divisor /* verilator public_flat_rd */;
    logic [3:0]  ier;
    logic        fifo_en;
    logic [1:0]  trig;
    logic [7:0]  lcr, scr;
    logic [4:0]  mcr;
    logic        dlab, loop_, fcr_wr;
    assign dlab   = lcr[7];
    assign loop_  = mcr[4];                                              // 回环：自己发、自己收，引脚上不动
    assign fcr_wr = wr && (a == 3'd2);
    always_ff @(posedge clk) begin
        if (rst) begin
            divisor <= DIV_RESET;
            ier     <= 4'd0;
            fifo_en <= 1'b0;
            trig    <= 2'd0;
            lcr     <= 8'h03;
            scr     <= 8'd0;
            mcr     <= 5'd0;
        end else if (wr) begin
            case (a)
                3'd0: if (dlab) divisor[7:0] <= wdata;
                3'd1: if (dlab) divisor[15:8] <= wdata;
                      else      ier <= wdata[3:0];
                3'd2: begin
                    fifo_en <= wdata[0];
                    if (wdata[0]) trig <= wdata[7:6];
                end
                3'd3: lcr <= wdata;
                3'd4: mcr <= wdata[4:0];
                3'd7: scr <= wdata;
                default: ;
            endcase
        end
    end

    // ── 分频：每 divisor 个时钟周期一个 tick，也就是 1/16 位 ──
    logic [15:0] div_cnt;
    logic        tick;
    assign tick = (div_cnt == 16'd0) && (divisor != 16'd0);
    always_ff @(posedge clk) begin
        if (rst || (wr && dlab && a <= 3'd1)) div_cnt <= 16'd0;
        else                                  div_cnt <= (div_cnt == 16'd0) ? divisor - 16'd1 : div_cnt - 16'd1;
    end

    // ── 发送：THR → FIFO → 移位寄存器。FIFO 关着的时候只用其中一格 ──
    logic       thr_wr, tx_pop, tx_empty, tx_full, tx_busy, tx_ready, tx_line, clear_tx;
    logic [7:0] tx_byte;
    logic [4:0] tx_count;
    assign thr_wr   = wr && (a == 3'd0) && !dlab;
    assign clear_tx = fcr_wr && (wdata[2] || wdata[0] != fifo_en);
    assign tx_pop   = tx_ready && !tx_empty;
    sfifo #(.W(8), .DEPTH(16)) u_txf (
        .clk, .rst, .clear(clear_tx), .push(thr_wr && (fifo_en || tx_empty)), .din(wdata),
        .pop(tx_pop), .dout(tx_byte), .empty(tx_empty), .full(tx_full), .count(tx_count)
    );
    uart16_tx u_tx (.clk, .rst, .tick, .valid(!tx_empty), .data(tx_byte), .ready(tx_ready), .busy(tx_busy), .tx(tx_line));
    assign tx = (tx_line || loop_) && !lcr[6];                           // LCR 第 6 位：把线拉低，发 break

    // ── 接收：移位寄存器 → FIFO → RBR。每个字节带着自己的错误标记 ──
    logic       got, frame_err, brk, rbr_rd, rx_empty, rx_full, rx_room, rx_push, clear_rx;
    logic [7:0] rx_byte;
    logic [9:0] rx_top;
    logic [4:0] rx_count;
    assign rbr_rd   = rd && (a == 3'd0) && !dlab;
    assign clear_rx = fcr_wr && (wdata[1] || wdata[0] != fifo_en);
    assign rx_room  = fifo_en ? !rx_full : rx_empty;
    assign rx_push  = got && rx_room;
    uart16_rx u_rx (.clk, .rst, .tick, .rx(loop_ ? tx_line : rx), .got, .data(rx_byte), .frame_err, .brk);
    sfifo #(.W(10), .DEPTH(16)) u_rxf (
        .clk, .rst, .clear(clear_rx), .push(rx_push), .din({brk, frame_err, rx_byte}),
        .pop(rbr_rd), .dout(rx_top), .empty(rx_empty), .full(rx_full), .count(rx_count)
    );

    // ── LSR：溢出记到有人读为止；坏帧、break 说的是最老的那个字节，读过 LSR 就不再重复说 ──
    logic       lsr_rd, overrun, top_told;
    logic [4:0] n_bad;                                                   // FIFO 里有几个带错误标记的字节
    logic [7:0] lsr;
    logic       all_sent /* verilator public_flat_rd */;                 // FIFO 空了，最后一帧也走完了
    assign lsr_rd   = rd && (a == 3'd5);
    assign all_sent = tx_empty && !tx_busy;
    always_ff @(posedge clk) begin
        if (rst) begin
            overrun  <= 1'b0;
            top_told <= 1'b0;
            n_bad    <= 5'd0;
        end else begin
            if (got && !rx_room)            overrun <= 1'b1;
            else if (lsr_rd)                overrun <= 1'b0;
            if (rbr_rd || rx_empty)         top_told <= 1'b0;
            else if (lsr_rd)                top_told <= 1'b1;
            if (clear_rx)                   n_bad <= 5'd0;
            else n_bad <= n_bad + 5'(rx_push && frame_err) - 5'(rbr_rd && !rx_empty && rx_top[8]);
        end
    end
    logic top_fe, top_bi;
    assign top_fe = rx_top[8] && !rx_empty && !top_told;
    assign top_bi = rx_top[9] && !rx_empty && !top_told;
    assign lsr = {fifo_en && n_bad != 5'd0, all_sent, tx_empty, top_bi, top_fe, 1'b0, overrun, !rx_empty};

    // ── 收到的字节凑不满触发个数，又有 4 个字节的时间没有动静：也要来一次中断，不然最后几个字会一直没人理 ──
    logic [9:0] idle;
    logic       stale;
    assign stale = (idle == 10'd640);                                    // 4 帧 × 10 位 × 16 个 tick
    always_ff @(posedge clk) begin
        if (rst || rx_empty || got || rbr_rd) idle <= 10'd0;
        else if (tick && !stale)              idle <= idle + 10'd1;
    end

    // ── “发送寄存器空了”是一个事件：变空的那一刻、或者空着的时候刚打开这个中断，都记一次；读走 IIR 或再写数据就清掉 ──
    logic       iir_rd, thre_event, thre_pend;
    logic [3:0] cause;
    assign iir_rd     = rd && (a == 3'd2);
    assign thre_event = (tx_pop && tx_count == 5'd1) || (wr && a == 3'd1 && !dlab && wdata[1] && !ier[1] && tx_empty);
    always_ff @(posedge clk) begin
        if (rst || thr_wr)                         thre_pend <= 1'b0;
        else if (thre_event)                       thre_pend <= 1'b1;
        else if (iir_rd && cause == 4'b0010)       thre_pend <= 1'b0;
    end

    // ── 中断：同时有几个原因，只报最要紧的那个 ──
    logic [4:0] level;
    always_comb begin
        case (trig)
            2'd0:    level = 5'd1;
            2'd1:    level = 5'd4;
            2'd2:    level = 5'd8;
            default: level = 5'd14;
        endcase
        if (!fifo_en) level = 5'd1;
        if      (ier[2] && (overrun || top_fe || top_bi)) cause = 4'b0110;     // 线路出错
        else if (ier[0] && rx_count >= level)             cause = 4'b0100;     // 收到的够多了
        else if (ier[0] && fifo_en && stale)              cause = 4'b1100;     // 不够多，但是等太久了
        else if (ier[1] && thre_pend)                     cause = 4'b0010;     // 可以再发了
        else                                              cause = 4'b0001;     // 没有事
    end
    assign irq = !cause[0];

    // ── 读：一个字的四个寄存器一起摆上，主设备取它要的那一段。只有地址指着的那一个算“被读过” ──
    logic [7:0] rbr, iir, msr;
    assign rbr = rx_empty ? 8'd0 : rx_top[7:0];
    assign iir = {fifo_en, fifo_en, 2'b00, cause};
    assign msr = loop_ ? {mcr[3], mcr[2], mcr[0], mcr[1], 4'd0} : 8'hb0;
    always_comb begin
        if (paddr[11:3] != 9'd0) prdata = 32'd0;
        else if (paddr[2])       prdata = {scr, msr, lsr, 3'd0, mcr};
        else if (dlab)           prdata = {lcr, iir, divisor};
        else                     prdata = {lcr, iir, 4'd0, ier, rbr};
    end

    logic unused;
    assign unused = &{1'b0, paddr[31:12], tx_full, ier[3]};
endmodule
