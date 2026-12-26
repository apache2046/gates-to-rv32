// QSPI 存储控制器：一片 flash（只读，可以直接从里面取指令执行）和一片 PSRAM（可读可写），共用一根时钟、
// 四根数据线，各有各的片选。对内是一个 mbus 从设备，看地址的三位分活：
//   第 28 位是 1    PSRAM，8 MiB
//   第 27 位是 1    “原样交换”，擦写 flash 靠它：写一个字，八个 4 位原样送上四根线，同时收回八个 4 位；
//                   读，得到上次收回来的。字地址的最低位是 0，flash 继续选中；是 1，做完就放开
//   其余            flash，16 MiB，只读；写它，回答出错
//
// 线上的样子（W25Q128JV 手册 Rev. M，APS6404L 手册 Rev. 2.3；地址低的字节先走，每个字节高 4 位先走）
//   flash 读   命令 EB，8 个时钟，只用 IO0 │ 地址 24 位、模式 8 位（写 FF），8 个时钟 │ 空 4 个 │ 数据，一个字 8 个
//   PSRAM 读   命令 EB、地址 24 位，8 个时钟（开机时已经用命令 35 切到四根线的 QPI 模式）    │ 空 6 个 │ 数据
//   PSRAM 写   命令 38、地址 24 位，8 个时钟                                                         │ 数据
//
// PSRAM 有一条硬规矩：片选一次最多低 8 微秒，不然它腾不出手来刷新自己，数据会丢。所以这里从不拉着它的片选等人：
//   主设备的下一个字还没有来、上一个字还没有取走，或者已经接连传到了 CHUNK 个字的边界，就放开，以后带着新地址重来。
// 同样是 8 MiB、同样的引脚，LY68L6400、ESP-PSRAM64H 比 APS6404L 慢一点：最后一个时钟之后片选还要保持 20 纳秒（不是 3），
// 两次之间要高 50 纳秒（不是 18）。所以这里多留一个周期再放开，放开以后至少高两个周期：哪一种买得到就焊哪一种。
// flash 没有 8 微秒的规矩：读完不放开，下一次要是正好接着读，命令、地址、空时钟全省了。
module qspi_mem #(
    parameter int POWERUP = 4096,                    // 复位以后先等这么多个周期：25 MHz 时 164 微秒，手册要 150。2 的幂，至少 32
    parameter int CHUNK   = 8                        // 2 的幂。8 个字占 78 个时钟，12.5 MHz 时是 6.3 微秒
) (
    input  logic           clk,
    input  logic           rst,
    input  mbus_pkg::req_t req,
    output mbus_pkg::rsp_t rsp,
    // 引脚。除了 sck，都由触发器直接给出
    output logic           sck,
    output logic [1:0]     cs_n,                     // [0] flash，[1] PSRAM
    output logic [3:0]     io_o,
    output logic [3:0]     io_oe,
    input  logic [3:0]     io_i
);
    localparam int PW = $clog2(POWERUP);
    localparam int CW = $clog2(CHUNK);

    typedef enum logic [3:0] {
        WAIT,                                        // 开机时的等待
        IDLE,
        CMD,                                         // 命令，一次一位，只走 IO0
        HEAD,                                        // 地址，PSRAM 连同命令，一次 4 位
        DUMMY,                                       // 空时钟：线掉头，存储器去找数据
        READ,
        TAKE,                                        // 等主设备给出要写的字
        SKIP,                                        // 只写一部分字节：找下一个要写的
        WRITE,
        RAW,                                         // 原样交换
        DRAIN,                                       // 写 flash：数据收下，扔掉
        GAP                                          // 放开片选。响应没有人取，也在这里等
    } state_t;
    state_t      state;
    logic [2:0]  c;                                  // 这一段已经走了几个时钟
    logic        ram, wr, raw;                       // 这次访问：是 PSRAM；是写；是原样交换
    logic [23:2] at;                                 // 正在传哪一个字
    logic [1:0]  off;                                // 一个字节一个字节写的时候，是这个字里的第几个
    logic [7:0]  left;                               // 这一拍之后还有几拍要读
    logic        more;                               // 这次访问还没有做完
    logic [31:0] sh;                                 // 移位寄存器，最先走的在最高 4 位
    logic [3:0]  mask;                               // 这个字里还没有写的字节，最低位对着 off 指的那个
    logic        full, last;                         // 四个字节全写；这是最后一拍写数据
    logic        open;                               // flash 没有放开
    logic        r_valid, r_last, r_err;

    // ── 开机时要说的五句话 ──
    //   flash：AB，从省电状态里醒来。FPGA 装完位流，可能顺手让它睡了
    //   PSRAM：F5 退出 QPI。按过复位键的话，它还在 QPI 里；要是不在，它只看见两个时钟，不成命令，不会理会
    //          66、99 复位；35 进入 QPI
    logic       boot;
    logic [2:0] step;
    logic [7:0] op;
    always_comb begin
        op = (ram && wr) ? 8'h38 : 8'heb;
        if (boot)
            case (step)
                3'd0:    op = 8'hab;
                3'd1:    op = 8'hf5;
                3'd2:    op = 8'h66;
                3'd3:    op = 8'h99;
                default: op = 8'h35;
            endcase
    end

    // ── 总线这一边 ──
    logic        to_ram, to_raw;                     // 新来的请求要去哪里
    logic        stuck, brim, r_more, go_on;
    logic [31:0] w_swap;
    assign to_ram = req.a_addr[28];
    assign to_raw = !to_ram && req.a_addr[27];
    assign stuck  = r_valid && !req.r_ready;         // 收好的字没有人取
    assign brim   = ram && (&at[2 +: CW]);           // 这是一段 CHUNK 个字里的最后一个
    assign r_more = (left != 8'd0);
    assign go_on  = !last && !brim && req.w_valid && req.w_strb == 4'hf;     // 下一个字已经摆在面前：接着写
    assign w_swap = {req.w_data[7:0], req.w_data[15:8], req.w_data[23:16], req.w_data[31:24]};
    always_comb begin
        rsp         = '0;
        rsp.a_ready = (state == IDLE);
        rsp.w_ready = (state == TAKE) || (state == DRAIN) || (state == WRITE && full && c == 3'd7 && go_on);
        rsp.r_valid = r_valid;
        rsp.r_data  = {sh[7:0], sh[15:8], sh[23:16], sh[31:24]};
        rsp.r_err   = r_err;
        rsp.r_last  = r_last;
    end

    // ── 状态机。线上的样子总比 state 晚一个周期：state 是 READ 的下个周期，那 4 位才在线上，周期末收下 ──
    logic cap, done;                                 // 这个周期末要收 4 位；而且是一个字的最后 4 位
    always_ff @(posedge clk) begin
        if (rst) begin
            state   <= WAIT;
            c       <= 3'd0;
            ram     <= 1'b0;
            wr      <= 1'b0;
            raw     <= 1'b0;
            at      <= '0;
            off     <= 2'd0;
            left    <= 8'd0;
            more    <= 1'b0;
            sh      <= 32'd0;
            mask    <= 4'd0;
            full    <= 1'b0;
            last    <= 1'b0;
            open    <= 1'b0;
            boot    <= 1'b1;
            step    <= 3'd0;
            r_valid <= 1'b0;
            r_last  <= 1'b0;
            r_err   <= 1'b0;
            cap     <= 1'b0;
            done    <= 1'b0;
        end else begin
            c    <= c + 3'd1;
            cap  <= (state == READ || state == RAW) && !stuck;
            done <= (state == READ) && c == 3'd7 && !stuck;
            // 收和发共用一个移位寄存器。RAW 的收比发晚一个周期，多移的那一次正好把第一次移进来的废物挤出去
            if ((cap && !stuck) || state == RAW || state == WRITE || (state == SKIP && !mask[0]))
                sh <= {sh[27:0], io_i};
            if (r_valid && req.r_ready) r_valid <= 1'b0;
            if (done) begin                          // 一个字收齐了。下个周期它摆在 rsp 上，下一个字的头 4 位那时已经在线上
                r_valid <= 1'b1;
                r_last  <= !r_more;
                more    <= r_more;
                left    <= left - 8'd1;
                at      <= at + 1'b1;
            end

            case (state)
                WAIT: begin                          // at 借来计时：开机等 POWERUP 个周期，每句话之间等它的 1/32（5 微秒）
                    at <= at + 1'b1;
                    c  <= 3'd0;
                    if (step == 3'd0 ? at[PW+2] : at[PW-3]) begin
                        at    <= '0;
                        state <= state_t'((step == 3'd1) ? HEAD : CMD);
                    end
                end

                IDLE: begin
                    c     <= 3'd0;
                    off   <= 2'd0;
                    r_err <= 1'b0;
                    if (req.a_valid) begin
                        ram  <= to_ram;
                        raw  <= to_raw;
                        wr   <= req.a_write;
                        at   <= req.a_addr[23:2];
                        left <= req.a_len;
                        more <= 1'b1;
                        open <= open && raw && to_raw;                 // 没有接着做同一件事，就要放开
                        if (req.a_write)      state <= state_t'((to_ram || to_raw) ? TAKE : DRAIN);
                        else if (to_raw)      state <= GAP;
                        else if (!open)       state <= state_t'(to_ram ? HEAD : CMD);
                        else if (!raw && !to_ram && req.a_addr[23:2] == at) begin
                            open  <= 1'b1;                             // 正好接着上次读：下一个字的头 4 位还在线上等着
                            state <= READ;
                        end else              state <= GAP;            // 先放开
                    end
                end

                CMD: if (c == 3'd7) state <= state_t'(boot ? GAP : HEAD);
                HEAD: begin
                    if (boot && c == 3'd1) state <= GAP;
                    if (c == 3'd7)         state <= state_t'(wr ? WRITE : DUMMY);
                end
                DUMMY: if (c == (ram ? 3'd5 : 3'd3)) begin
                    c     <= 3'd0;
                    state <= READ;
                end
                READ: begin
                    if (c == 3'd7 && (!r_more || brim)) begin
                        open  <= !ram;
                        state <= GAP;
                    end
                    if (stuck) begin                 // 上一个字没有人取，下一个已经来了。不要它，以后重读
                        open  <= 1'b0;
                        state <= GAP;
                    end
                end

                TAKE: begin
                    c <= 3'd0;
                    if (req.w_valid) begin
                        sh   <= w_swap;
                        mask <= req.w_strb;
                        full <= (req.w_strb == 4'hf);
                        last <= req.w_last;
                        off  <= 2'd0;
                        if (raw)                       state <= RAW;
                        else if (req.w_strb == 4'hf)   state <= HEAD;
                        else                           state <= SKIP;
                    end
                end
                SKIP: begin                          // 不写的字节移走，两个周期一个；要写的，每个字节另起一次访问
                    c <= {2'b00, !c[0]};
                    if (mask == 4'd0) state <= GAP;
                    else if (mask[0]) begin
                        c     <= 3'd0;
                        state <= HEAD;
                    end else if (c[0]) begin
                        mask <= {1'b0, mask[3:1]};
                        off  <= off + 2'd1;
                    end
                end
                WRITE: begin
                    if (full && c == 3'd7) begin
                        if (go_on) begin
                            sh   <= w_swap;
                            last <= req.w_last;
                            at   <= at + 1'b1;
                        end else begin
                            mask  <= 4'd0;
                            state <= GAP;
                        end
                    end
                    if (!full && c == 3'd1) begin
                        mask  <= {1'b0, mask[3:1]};
                        off   <= off + 2'd1;
                        state <= GAP;
                    end
                end
                RAW: if (c == 3'd7) begin
                    mask  <= 4'd0;
                    open  <= !at[2];
                    state <= GAP;
                end
                DRAIN: if (req.w_valid && req.w_last) begin
                    mask  <= 4'd0;
                    last  <= 1'b1;
                    r_err <= 1'b1;
                    state <= GAP;
                end

                // 等三样：最后 4 位收下了，响应取走了，片选真的升上去了（flash 不放开的时候不用等它）
                GAP: if (!cap && !stuck && (open || cs_n == 2'b11)) begin
                    c <= 3'd0;
                    if (boot) begin
                        step  <= step + 3'd1;
                        ram   <= 1'b1;
                        boot  <= (step != 3'd4);
                        state <= state_t'((step == 3'd4) ? IDLE : WAIT);
                    end else if (!more) begin
                        state <= IDLE;
                    end else if (wr) begin
                        if (mask != 4'd0) state <= SKIP;
                        else if (!last) begin
                            at    <= at + 1'b1;
                            state <= TAKE;
                        end else begin               // 全部写完，回答一声
                            r_valid <= 1'b1;
                            r_last  <= 1'b1;
                            more    <= 1'b0;
                        end
                    end else if (raw) begin          // 读上次收回来的：sh 里就是
                        r_valid <= 1'b1;
                        r_last  <= !r_more;
                        more    <= r_more;
                        left    <= left - 8'd1;
                    end else begin
                        state <= state_t'(ram ? HEAD : CMD);
                    end
                end
                default: state <= WAIT;
            endcase
        end
    end

    // ── 引脚 ──
    logic        active, run;                        // run：这个周期里 SCK 要跳一次
    logic [31:0] head;
    assign active = (state == CMD) || (state == HEAD) || (state == DUMMY) || (state == READ) || (state == WRITE) || (state == RAW);
    assign head   = ram ? {op, 1'b0, at[22:2], off} : {at, off, 8'hff};
    always_ff @(posedge clk) begin
        // run：最后一个时钟之后再多选中一个周期。它不看 rst：复位可能来在做到一半的时候，时钟先停，片选下个周期才放开，照样守规矩
        cs_n <= (active || run || open) ? {!ram, ram} : 2'b11;
        if (rst) begin
            run   <= 1'b0;
            io_o  <= 4'd0;                           // APS6404L：上电的头 150 微秒里，SCK 和四根数据线都要是低电平
            io_oe <= 4'h0;                           // 对方可能正在送数据，还没有松手
        end else begin
            run  <= active;
            // 读的时候放手。闲着的时候由我们驱动，免得线悬空；但是片选要先高满一个周期，因为对方 7 ns 以后才松手，
            // 两边一起推是要短路的
            case (state)
                CMD, RAW:    io_oe <= 4'b1101;
                HEAD, WRITE: io_oe <= 4'b1111;
                DUMMY, READ: io_oe <= 4'b0000;
                default:     io_oe <= {4{cs_n == 2'b11}};
            endcase
            // 单线模式里 IO2、IO3 是 flash 的“写保护”和“暂停”，都是低有效，让它们保持 1
            if (state == CMD)                         io_o <= {3'b110, op[3'd7 - c]};
            if (state == HEAD)                        io_o <= head[5'd31 - {c, 2'b00} -: 4];
            if (state == WRITE || state == RAW)       io_o <= sh[31:28];
        end
    end

    // SCK 和 clk 一样快，又要比数据晚半个周期。直接写 clk && run 会有毛刺：两个信号一起变的时候，谁先谁后说不准。
    // 办法是两只触发器，一只用上升沿、一只用下降沿，输出是两者的异或：每一刻只有一只在变，异或的结果就只跳一次。
    //   run = 1 的周期：开头 SCK = 0，存储器换下一个数据；正中间升起来，存储器采样；周期末落下
    logic up, down;
    always_ff @(posedge clk) up   <= !rst && down;
    always_ff @(negedge clk) down <= !rst && (run ? !up : up);
    assign sck = up ^ down;

    logic unused;
    assign unused = &{1'b0, req.a_addr[31:29], req.a_addr[26:24], req.a_addr[1:0], at[23]};
endmodule
