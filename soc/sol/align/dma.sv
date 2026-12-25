// 参考答案：缓冲加大到 32 个字，当成一个环形缓冲用。读看源的对齐，写看目的的对齐，两边各走各的。
//   0x00  SRC     从哪里搬（4 的倍数）；FILL = 1 时，它就是要填的那个字
//   0x04  DST     搬到哪里（4 的倍数）
//   0x08  LEN     第 27 – 0 位：多少个字节（4 的倍数）；第 31 位 FILL：不读，把 SRC 里的字反复写进去
//   0x0c  NEXT    这一段做完，接着做哪一段：下一个描述符的地址（16 的倍数），0 = 没有了
//   0x10  CTRL    第 0 位 GO：写 1 开始；第 1 位 IE：全部做完就中断
//   0x14  STATUS  第 0 位 BUSY；第 1 位 DONE：做完了，写 1 清掉；第 2 位 ERR：出错停下了，写 1 清掉
// 描述符是放在内存里的四个字，次序和前四个寄存器一样。LEN = 0 就直接去取 NEXT 指的那一个，所以也可以只写 NEXT 再 GO。
// BUSY 的时候读 SRC、DST、LEN，看到的是进度；写它们不起作用。出错以后，它们停在没有做成的那一串的开头。
module dma (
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
    // mbus 主设备
    output mbus_pkg::req_t m_req,
    input  mbus_pkg::rsp_t m_rsp,
    output logic        irq
);
    typedef enum logic [2:0] {IDLE, PICK, READ, WRITE, DESC} state_t;
    state_t      state;
    logic [31:0] src, dst, next;
    logic [27:0] left, ask;                          // 这一段还有几个字节没有写出去，还有几个没有读进来
    logic        fill, ie, done, err;

    logic       wr;
    logic [9:0] a;
    assign pready  = 1'b1;
    assign pslverr = 1'b0;
    assign a       = paddr[11:2];
    assign wr      = psel && penable && pwrite && (pstrb == 4'hf);

    // ── 一串最多几个字：2 的幂，地址对齐到它，也不能超过 n 个字 ──
    function automatic logic [3:0] longest(input logic [3:0] at, input logic [25:0] n);
        if      (at[3:0] == 4'd0 && n >= 26'd16) longest = 4'd15;
        else if (at[2:0] == 3'd0 && n >= 26'd8)  longest = 4'd7;
        else if (at[1:0] == 2'd0 && n >= 26'd4)  longest = 4'd3;
        else if (at[0]   == 1'b0 && n >= 26'd2)  longest = 4'd1;
        else                                     longest = 4'd0;
    endfunction
    logic [3:0] span_r, span_w;                      // 接下来能读几个、能写几个（减 1）
    logic [5:0] held;                                // 缓冲里有几个字
    logic       crooked, can_read;
    assign crooked  = (dst[1:0] != 2'd0) || (left[1:0] != 2'd0) || (!fill && src[1:0] != 2'd0);
    assign span_r   = longest(src[5:2], ask[27:2]);
    assign span_w   = longest(dst[5:2], fill ? left[27:2] : {20'd0, held});
    assign can_read = !fill && (ask != 28'd0) && (held + {2'd0, span_r} < 6'd32);  // 整串都放得下

    // ── 缓冲：读进来的先放在这里 ──
    logic [31:0] store [0:31];
    logic [4:0]  head, tail;                         // 下一个放在哪里，下一个从哪里取
    logic [3:0]  n_r, n_w, last;                     // 收到第几个、写出第几个；这一串的最后一个是第几个
    logic        a_todo, w_todo;                     // 请求、写数据还没有交出去
    logic        got;                                // 这个周期取走了一拍响应
    assign got = m_rsp.r_valid && m_req.r_ready;
    always_ff @(posedge clk) if (state == READ && got) store[head] <= m_rsp.r_data;

    always_comb begin
        m_req         = '0;
        m_req.a_valid = a_todo;
        m_req.a_write = (state == WRITE);
        m_req.a_addr  = (state == DESC) ? {next[31:4], 4'd0} : (state == WRITE) ? dst : src;
        m_req.a_len   = {4'd0, last};
        m_req.w_valid = w_todo;
        m_req.w_data  = fill ? src : store[tail];
        m_req.w_strb  = 4'hf;
        m_req.w_last  = (n_w == last);
        m_req.r_ready = (state == READ || state == WRITE || state == DESC);
    end

    logic [31:0] step;                               // 这一串有几个字节
    assign step = {26'd0, last, 2'b00} + 32'd4;

    always_ff @(posedge clk) begin
        if (rst) begin
            state  <= IDLE;
            src    <= 32'd0;
            dst    <= 32'd0;
            next   <= 32'd0;
            left   <= 28'd0;
            ask    <= 28'd0;
            held   <= 6'd0;
            head   <= 5'd0;
            tail   <= 5'd0;
            fill   <= 1'b0;
            ie     <= 1'b0;
            done   <= 1'b0;
            err    <= 1'b0;
            n_r    <= 4'd0;
            n_w    <= 4'd0;
            last   <= 4'd0;
            a_todo <= 1'b0;
            w_todo <= 1'b0;
        end else begin
            if (wr && a == 10'd4) ie <= pwdata[1];
            if (wr && a == 10'd5) begin
                if (pwdata[1]) done <= 1'b0;
                if (pwdata[2]) err  <= 1'b0;
            end
            if (a_todo && m_rsp.a_ready)      a_todo <= 1'b0;
            if (w_todo && m_rsp.w_ready) begin
                n_w <= n_w + 4'd1;
                if (!fill) tail <= tail + 5'd1;      // 填的时候没有从缓冲里取东西
                if (n_w == last) w_todo <= 1'b0;
            end

            case (state)
                IDLE: if (wr)
                    case (a)
                        10'd0:   src          <= pwdata;
                        10'd1:   dst          <= pwdata;
                        10'd2:   {fill, left, ask} <= {pwdata[31], pwdata[27:0], pwdata[27:0]};
                        10'd3:   next         <= pwdata;
                        10'd4:   if (pwdata[0]) begin
                            done  <= 1'b0;
                            err   <= 1'b0;
                            state <= PICK;
                        end
                        default: ;
                    endcase
                PICK: begin                          // 决定下一步做什么，一个周期
                    n_r <= 4'd0;
                    n_w <= 4'd0;
                    if (left == 28'd0 && next[31:4] == 28'd0) begin
                        done  <= 1'b1;
                        state <= IDLE;
                    end else if (left == 28'd0) begin
                        last   <= 4'd3;
                        a_todo <= 1'b1;
                        state  <= DESC;
                    end else if (crooked) begin
                        {done, err} <= 2'b11;
                        state       <= IDLE;
                    end else begin                   // 放得下就接着读，放不下（或者读完了）就写
                        last   <= can_read ? span_r : span_w;
                        a_todo <= 1'b1;
                        w_todo <= !can_read;
                        if (can_read) state <= READ;
                        else          state <= WRITE;
                    end
                end
                READ: if (got) begin
                    n_r  <= n_r + 4'd1;
                    head <= head + 5'd1;
                    if (m_rsp.r_err) err <= 1'b1;
                    if (m_rsp.r_last) begin
                        if (err || m_rsp.r_err) begin
                            done  <= 1'b1;
                            state <= IDLE;
                        end else begin
                            src   <= src + step;
                            ask   <= ask - step[27:0];
                            held  <= held + {2'd0, last} + 6'd1;
                            state <= PICK;
                        end
                    end
                end
                WRITE: if (got) begin                // 写只有一拍响应：全部写进去了
                    if (m_rsp.r_err) begin
                        {done, err} <= 2'b11;
                        state       <= IDLE;
                    end else begin
                        if (!fill) held <= held - {2'd0, last} - 6'd1;
                        dst   <= dst + step;
                        left  <= left - step[27:0];
                        state <= PICK;
                    end
                end
                DESC: if (got) begin                 // 四个字依次落进四个寄存器
                    n_r <= n_r + 4'd1;
                    case (n_r[1:0])
                        2'd0: src          <= m_rsp.r_data;
                        2'd1: dst          <= m_rsp.r_data;
                        2'd2: {fill, left, ask} <= {m_rsp.r_data[31], m_rsp.r_data[27:0], m_rsp.r_data[27:0]};
                        2'd3: next         <= m_rsp.r_data;
                    endcase
                    if (m_rsp.r_err) err <= 1'b1;
                    if (m_rsp.r_last) begin
                        if (err || m_rsp.r_err) begin
                            done  <= 1'b1;
                            state <= IDLE;
                        end else begin
                            state <= PICK;
                        end
                    end
                end
                default: state <= IDLE;
            endcase

            // 出错停下：读进来还没有写出去的不要了，SRC 退回到第一个没有写成的字
            if (state == IDLE && err && held != 6'd0) begin
                src  <= src - {24'd0, held, 2'b00};
                ask  <= left;
                held <= 6'd0;
                head <= 5'd0;
                tail <= 5'd0;
            end else if (state == IDLE && held == 6'd0) begin
                head <= 5'd0;
                tail <= 5'd0;
            end
        end
    end
    assign irq = ie && done;

    always_comb begin
        case (a)
            10'd0:   prdata = src;
            10'd1:   prdata = dst;
            10'd2:   prdata = {fill, 3'd0, left};
            10'd3:   prdata = next;
            10'd4:   prdata = {30'd0, ie, 1'b0};
            10'd5:   prdata = {29'd0, err, done, state != IDLE};
            default: prdata = 32'd0;
        endcase
    end

    logic unused;
    assign unused = &{1'b0, paddr[31:12], paddr[1:0], next[3:0], step[31:28]};
endmodule
