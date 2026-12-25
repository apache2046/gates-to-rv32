// 参考答案：窗口记得刚读过的那个字。改动都带着 have 或者 kept。
// SPI 主设备，外加一个 flash 的只读窗口。两样共用一个移位器和同一组引脚。
//   0x00  DATA    写：排进要发的一个字节。读：取走收到的一个字节，第 31 位为 1 说明没有（两边各能排 8 个）
//   0x04  STATUS  只读。第 0 位 BUSY：还有字节没换完；第 1 位 ROOM：DATA 还写得进去；第 7 – 4 位：收到了几个没取
//   0x08  CTRL    第 7 – 0 位 DIV：SCK = 时钟 ÷ (2 × (DIV + 1))；第 8 位 IE：换完了（BUSY = 0）就中断
//   0x0c  CS      第 i 位写 1：选中第 i 个设备（引脚拉低）。0 号是 flash
//   0x10  WIN     窗口读 flash 用的命令：第 7 – 0 位是命令字节，第 9 – 8 位是地址之后要空几个字节
// 发一个字节的同时一定收回一个。收到的没有地方放，就先不发下一个，所以不会丢。
//
// 窗口（mbus 从设备）：读 0x2000_0000 + A，就从 flash 的第 A 个字节取一个字回来，软件不用管 SPI。
//   读完不放开片选：接着读下一个字，省掉重发命令和地址。软件自己占着 SPI 的时候来读窗口，回答出错；写窗口也是。
module spi (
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
    // flash 窗口：mbus 从设备
    input  mbus_pkg::req_t win_req,
    output mbus_pkg::rsp_t win_rsp,
    // 引脚与中断
    output logic        sck,
    output logic        mosi,
    input  logic        miso,
    output logic [1:0]  cs_n,
    output logic        irq
);
    localparam logic [2:0] REST = 3'd5;              // 片选至少要高这么多个周期，flash 才认得出又是一条新命令

    // ── 寄存器 ──
    logic       wr, rd;
    logic [2:0] a;
    logic [7:0] div, win_op;
    logic [1:0] want_cs, win_gap;
    logic       ie;
    assign pready  = 1'b1;
    assign pslverr = 1'b0;
    assign a       = paddr[4:2];
    assign wr      = psel && penable && pwrite && (pstrb == 4'hf) && (paddr[11:5] == 7'd0);
    assign rd      = psel && penable && !pwrite && (paddr[11:5] == 7'd0);
    always_ff @(posedge clk) begin
        if (rst) begin
            div     <= 8'd1;
            ie      <= 1'b0;
            want_cs <= 2'b00;
            win_op  <= 8'h03;                        // READ：任何一片 SPI flash 都认得
            win_gap <= 2'd0;
        end else if (wr) begin
            case (a)
                3'd2:    {ie, div} <= pwdata[8:0];
                3'd3:    want_cs <= pwdata[1:0];
                3'd4:    {win_gap, win_op} <= pwdata[9:0];
                default: ;
            endcase
        end
    end

    // ── 一个移位器，两个用户：软件（两个 FIFO）和窗口 ──
    logic       byte_valid, byte_ready, busy, done, take;
    logic [7:0] byte_out, byte_in;
    logic       by_win, by_data;                     // 正在换的这个字节是谁的；是不是窗口要的数据
    spi_shift u_shift (
        .clk, .rst, .div, .valid(byte_valid), .tx(byte_out), .ready(byte_ready), .busy, .done, .rx(byte_in), .sck, .mosi, .miso
    );
    assign take = byte_valid && byte_ready;

    // ── 软件这一边 ──
    logic       tx_empty, tx_full, rx_empty, rx_full, sw_valid, sw_pins, sw_busy;
    logic [7:0] tx_top, rx_top;
    logic [3:0] tx_count, rx_count;
    sfifo #(.W(8), .DEPTH(8)) u_tx (
        .clk, .rst, .clear(1'b0), .push(wr && a == 3'd0), .din(pwdata[7:0]), .pop(take && sw_valid), .dout(tx_top),
        .empty(tx_empty), .full(tx_full), .count(tx_count)
    );
    sfifo #(.W(8), .DEPTH(8)) u_rx (
        .clk, .rst, .clear(1'b0), .push(done && !by_win), .din(byte_in), .pop(rd && a == 3'd0), .dout(rx_top),
        .empty(rx_empty), .full(rx_full), .count(rx_count)
    );
    assign sw_valid = !tx_empty && sw_pins && (rx_count + 4'(busy) < 4'd8);      // 正在换的那个字节，也要给它留个位置
    assign sw_busy  = !tx_empty || (busy && !by_win);
    assign irq      = ie && !sw_busy;

    // ── 窗口这一边：选中 → 命令、3 个字节的地址、空字节 → 数据，每 4 个字节一拍 ──
    typedef enum logic [2:0] {IDLE, GIVE, OPEN, CMD, DATA, BEAT, DRAIN, FAIL} state_t;
    state_t      state;
    logic        win_cs;                             // 窗口选中了 flash；一次访问结束之后也不放开
    logic [21:0] at, next;                           // 正在读第几个字；一直不放开的话，flash 接着会给出第几个字
    logic [7:0]  left;                               // 这一拍之后还有几拍
    logic [2:0]  n_out;                              // 这一段已经送出几个字节
    logic [1:0]  n_in;                               // 这个字已经收回几个字节
    logic [31:0] word;
    logic        have;                               // word 里是完整的一个字，还算数
    logic [21:0] kept;                               // 它是第几个字
    logic        cs0, cs1;                           // 引脚上真正的样子，1 = 选中
    logic [2:0]  rest;

    assign sw_pins = (state == IDLE) && !win_cs && ({cs1, cs0} == want_cs);
    always_comb begin
        byte_valid = sw_valid;
        byte_out   = tx_top;
        if (state == CMD) begin
            byte_valid = cs0;
            case (n_out)
                3'd0:    byte_out = win_op;
                3'd1:    byte_out = at[21:14];
                3'd2:    byte_out = at[13:6];
                3'd3:    byte_out = {at[5:0], 2'b00};
                default: byte_out = 8'd0;
            endcase
        end else if (state == DATA) begin
            byte_valid = (n_out != 3'd4);
            byte_out   = 8'd0;                       // 读的时候送什么都行，对方不看
        end
    end

    always_comb begin
        win_rsp         = '0;
        win_rsp.a_ready = (state == IDLE);
        win_rsp.w_ready = (state == DRAIN);
        win_rsp.r_valid = (state == BEAT) || (state == FAIL);
        win_rsp.r_data  = word;
        win_rsp.r_err   = (state == FAIL);
        win_rsp.r_last  = (left == 8'd0);
    end

    always_ff @(posedge clk) begin
        if (rst) begin
            state   <= IDLE;
            win_cs  <= 1'b0;
            at      <= 22'd0;
            next    <= 22'd0;
            left    <= 8'd0;
            n_out   <= 3'd0;
            n_in    <= 2'd0;
            word    <= 32'd0;
            by_win  <= 1'b0;
            by_data <= 1'b0;
            have    <= 1'b0;
            kept    <= 22'd0;
        end else begin
            if (take) begin
                by_win  <= (state != IDLE);
                by_data <= (state == DATA);
                n_out   <= n_out + 3'd1;
            end
            if (done && by_data) begin               // 先来的字节地址低，落在字的低位
                word <= {byte_in, word[31:8]};
                n_in <= n_in + 2'd1;
                have <= (n_in == 2'd3);              // 只移进来一半的时候，不是一个能用的字
                kept <= at;
            end
            if (want_cs[0]) have <= 1'b0;            // 软件要用 flash 了：它可能去擦、去写
            case (state)
                IDLE: begin
                    n_out <= 3'd0;
                    if (win_req.a_valid) begin
                        at   <= win_req.a_addr[23:2];
                        left <= win_req.a_write ? 8'd0 : win_req.a_len;
                        if (win_req.a_write)                                         state <= DRAIN;
                        else if (want_cs != 2'b00 || sw_busy)                        state <= FAIL;
                        else if (have && kept == win_req.a_addr[23:2] && win_req.a_len == 8'd0) state <= BEAT;
                        else if (win_cs && win_req.a_addr[23:2] == next)             state <= DATA;
                        else begin
                            win_cs <= 1'b0;
                            state  <= OPEN;
                        end
                    end else if (win_cs && (want_cs != 2'b00 || !tx_empty)) begin
                        win_cs <= 1'b0;              // 软件要用，让给它
                        state  <= GIVE;
                    end
                end
                GIVE: state <= IDLE;                 // 空出这一个周期，片选才会真的回到高电平，而不是从窗口手里直接交给软件
                OPEN: begin                          // 片选先回到高电平，再重新选中
                    win_cs <= 1'b1;
                    state  <= CMD;
                end
                CMD: if (take && n_out == 3'd3 + 3'(win_gap)) begin
                    n_out <= 3'd0;
                    state <= DATA;
                end
                DATA: if (done && by_data && n_in == 2'd3) state <= BEAT;
                BEAT: if (win_req.r_ready) begin
                    n_out <= 3'd0;
                    left  <= left - 8'd1;
                    at    <= at + 22'd1;
                    next  <= at + 22'd1;
                    if (left == 8'd0) state <= IDLE;
                    else              state <= DATA;
                end
                DRAIN: if (win_req.w_valid && win_req.w_last) state <= FAIL;     // 写不了：数据收下，扔掉
                FAIL: if (win_req.r_ready) begin
                    left <= left - 8'd1;
                    if (left == 8'd0) state <= IDLE;
                end
                default: state <= IDLE;
            endcase
        end
    end

    // ── 片选引脚：想选中的时候，先保证它已经高了 REST 个周期 ──
    logic ask0;
    assign ask0 = win_cs || (state == IDLE && want_cs[0]);
    always_ff @(posedge clk) begin
        if (rst) begin
            cs0  <= 1'b0;
            cs1  <= 1'b0;
            rest <= REST;
        end else begin
            if (!ask0)             cs0 <= 1'b0;
            else if (rest == 3'd0)  cs0 <= 1'b1;
            if (cs0 && !ask0)      rest <= REST;
            else if (rest != 3'd0)  rest <= rest - 3'd1;
            cs1 <= (state == IDLE) && !win_cs && want_cs[1];
        end
    end
    assign cs_n = ~{cs1, cs0};

    always_comb begin
        prdata = 32'd0;
        if (paddr[11:5] == 7'd0)
            case (a)
                3'd0:    prdata = {rx_empty, 23'd0, rx_empty ? 8'd0 : rx_top};
                3'd1:    prdata = {24'd0, rx_count, 2'b00, !tx_full, sw_busy};
                3'd2:    prdata = {23'd0, ie, div};
                3'd3:    prdata = {30'd0, want_cs};
                3'd4:    prdata = {22'd0, win_gap, win_op};
                default: ;
            endcase
    end

    logic unused;
    assign unused = &{1'b0, paddr[31:12], paddr[1:0], pwdata[31:10], tx_count, rx_full, win_req.a_addr[31:24], win_req.a_addr[1:0], win_req.w_data, win_req.w_strb};
endmodule
