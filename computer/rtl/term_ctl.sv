// 终端的大脑：字节一个一个来，由它决定往字符内存的哪一格写什么，光标去哪里，画面要不要滚动。
//
//   普通字符   写在光标那一格，光标右移。写满一行不马上换行，等下一个字符来了再换（老终端都这样，shell 靠这个算位置）
//   控制字符   08 退一格  09 到下一个 8 的倍数  0a 换行（自带回车，所以只发 \n 的程序也不会斜着走）  0d 回车
//   转义序列   ESC [ 行 ; 列 H 或 f   光标移到那里，从 1 数起          ESC [ n A  B  C  D   上 下 右 左
//              ESC [ J  擦到屏幕末尾   ESC [ 2 J  擦掉全屏            ESC [ K   擦到行末
//              ESC [ … m  颜色：0 复原  1 加亮  7 反色  22 27 取消  30–37 39 90–97 字  40–47 49 100–107 底
//              ESC [ 6 n  问光标在哪里   ESC [ ? 25 h / l  显示 / 藏起光标    ESC c  全部复原
//   认不得的转义序列整个跳过。大于 127 的字节是 UTF-8：一个字不管几个字节，只画一个方框
//
// 做法：地址不靠算，靠走。光标的地址 cursor 只会四种动作：左右各一格，上下各一行（± 80），每个周期一步，到了 2000 个格子的
// 边界就绕回去。“移到第 r 行第 c 列”就是先走到左上角，再往下走、往右走。最慢的全屏擦除要 2300 个周期，
// 而串口一个字节要 6400 个，来得及。
// 行号、列号用十进制记（BCD，一位数字占 4 位）：转义序列里的数字本来就是十进制的，收来就能直接比，答话时也能直接发出去。
module term_ctl (
    input  logic        clk,
    input  logic        rst,
    input  logic        got,                 // 来了一个字节；ch 一直保持到下一个来
    input  logic [7:0]  ch,
    // 字符内存的写口
    output logic        we,
    output logic [15:0] wdata,               // 写在 cursor 那一格。高 8 位颜色：底色在前，字色在后
    // 给画面
    output logic [10:0] top,                 // 画面从哪一格开始
    output logic [10:0] cursor,              // 光标在哪一格
    output logic        cursor_on,
    // 有人问光标在哪里
    output logic        ask,
    output logic [7:0]  row,                 // BCD，1 – 25
    output logic [7:0]  col                  // BCD，1 – 80
);
    typedef enum logic [3:0] {READY, LEFT, UP, DOWN, RIGHT, COUNT, TAB, NEWLINE, FILL} job_t;
    typedef enum logic [1:0] {TEXT, ESC, CSI, SKIP} parse_t;
    typedef enum logic [1:0] {DO_CR, DO_LF, DO_GOTO, DO_CLEAR} plan_t;       // 走到行首以后接着做什么
    typedef enum logic [1:0] {GO_L, GO_R, GO_U, GO_D} dir_t;
    job_t   job;
    parse_t st;
    plan_t  plan;
    dir_t   count_dir;

    logic       fresh, have;                 // 刚来了一个字节；有一个字节没处理
    logic       wrap, whole;                 // 写满了一行；FILL 要擦到屏幕末尾
    logic [7:0] p, first;                    // 正在收的参数，上一个参数。都是两位十进制数，再大的只留最后两位
    logic       big, two, priv;              // 参数超过两位；有过分号；有过问号

    // ── 走一步 ──
    // 往下一行是 + 80。要是走过了 1999，应当再减 2000；11 位的加法本来就丢掉 2048 的倍数，所以减 2000 等于加 48，合起来是 + 128。
    // 另外三种同理
    logic        step, last_col, last_row, first_col, first_row;
    dir_t        dir;
    logic [10:0] delta;
    assign first_col = (col == 8'h01);
    assign last_col  = (col == 8'h80);
    assign first_row = (row == 8'h01);
    assign last_row  = (row == 8'h25);
    always_comb begin
        case (dir)
            GO_L:    delta = (cursor == 11'd0)       ? -11'd49  : -11'd1;
            GO_R:    delta = (cursor == 11'd1999)    ? 11'd49   : 11'd1;
            GO_U:    delta = (cursor < 11'd80)       ? -11'd128 : -11'd80;
            default: delta = (cursor[10:7] == 4'hf)  ? 11'd128  : 11'd80;            // 从 1920 起是圈里的最后一行
        endcase
    end

    function automatic logic [7:0] inc(input logic [7:0] v);
        inc = (v[3:0] == 4'd9) ? {v[7:4] + 4'd1, 4'd0} : {v[7:4], v[3:0] + 4'd1};
    endfunction
    function automatic logic [7:0] dec(input logic [7:0] v);
        dec = (v[3:0] == 4'd0) ? {v[7:4] - 4'd1, 4'd9} : {v[7:4], v[3:0] - 4'd1};
    endfunction

    // ── 颜色 ── pen 是现在用的；pen_try 在收参数的时候边收边改，最后的字母是 m 才算数
    typedef struct packed {
        logic       rev;
        logic [3:0] bg;
        logic [3:0] fg;
    } pen_t;
    localparam pen_t PLAIN = {1'b0, 4'd0, 4'd7};
    pen_t pen, pen_try, pen_new;
    always_comb begin
        pen_new = pen_try;
        case ({big, p})
            9'h000: pen_new = PLAIN;
            9'h001: pen_new.fg[3] = 1'b1;
            9'h007: pen_new.rev   = 1'b1;
            9'h022: pen_new.fg[3] = 1'b0;
            9'h027: pen_new.rev   = 1'b0;
            9'h039: pen_new.fg    = 4'd7;
            9'h049: pen_new.bg    = 4'd0;
            default:
                if (!p[3])
                    case ({big, p[7:4]})
                        5'h03:   pen_new.fg[2:0] = p[2:0];
                        5'h09:   pen_new.fg      = {1'b1, p[2:0]};
                        5'h04:   pen_new.bg      = {1'b0, p[2:0]};
                        5'h10:   pen_new.bg      = {1'b1, p[2:0]};
                        default: ;
                    endcase
        endcase
    end

    // 这是哪一类字节，先认好，存一级：这块逻辑后面跟着整个状态机，一个周期里走不完
    logic printable, digit, final_, at_ready;
    always_ff @(posedge clk) begin
        printable <= (ch >= 8'h20 && ch < 8'h7f) || ch >= 8'hc0;         // 80 – bf 是 UTF-8 里跟在后面的字节
        digit     <= (ch[7:4] == 4'h3) && (ch[3:0] <= 4'd9);
        final_    <= (ch >= 8'h40) && (ch < 8'h7f);
        fresh     <= got && !rst;
    end
    assign at_ready = (job == READY) && have;

    // ── 这个周期写不写，走不走 ──
    logic put;
    assign put   = at_ready && st == TEXT && printable && !wrap;
    assign we    = put || (job == FILL);
    assign wdata = {pen.rev ? {pen.fg, pen.bg} : {pen.bg, pen.fg}, (job == FILL) ? 8'h20 : ch[7] ? 8'h7f : ch};
    always_comb begin
        dir  = GO_R;
        step = 1'b0;
        case (job)
            READY:   step = put && !last_col;
            LEFT:    begin dir = GO_L; step = !first_col; end
            UP:      begin dir = GO_U; step = !first_row; end
            DOWN:    begin dir = GO_D; step = !(row == first || first == 8'h00 || last_row); end
            RIGHT:   step = !(col == p || p == 8'h00 || last_col);
            TAB:     step = !last_col;
            NEWLINE: begin dir = GO_D; step = 1'b1; end
            FILL:    step = !(last_col && (!whole || last_row));
            COUNT: begin
                dir = count_dir;
                case (count_dir)
                    GO_L:    step = !first_col;
                    GO_R:    step = !last_col;
                    GO_U:    step = !first_row;
                    default: step = !last_row;
                endcase
            end
            default: ;
        endcase
    end

    logic [2:0] c8;                          // 列号除以 8 的余数，制表符用
    always_ff @(posedge clk) begin
        ask <= 1'b0;
        if (rst) begin
            job       <= FILL;               // 上电以后先擦一遍屏幕
            st        <= TEXT;
            plan      <= DO_GOTO;
            count_dir <= GO_L;
            have      <= 1'b0;
            wrap      <= 1'b0;
            whole     <= 1'b1;
            {p, first, big, two, priv} <= '0;
            pen       <= PLAIN;
            pen_try   <= PLAIN;
            top       <= 11'd0;
            cursor    <= 11'd0;
            cursor_on <= 1'b1;
            row       <= 8'h01;
            col       <= 8'h01;
            c8        <= 3'd0;
        end else begin
            if (fresh) have <= 1'b1;

            // ── 光标 ──
            if (step) begin
                cursor <= cursor + delta;
                case (dir)
                    GO_L: begin col <= dec(col); c8 <= c8 - 3'd1; end
                    GO_R: begin
                        col <= last_col ? 8'h01 : inc(col);                  // 只有 FILL 会在行末接着走
                        c8  <= c8 + 3'd1;
                        if (last_col) row <= inc(row);
                    end
                    GO_U: row <= dec(row);
                    default: if (!last_row) row <= inc(row);                 // 在最后一行换行：行号不变，画面往上走
                endcase
            end

            case (job)
                LEFT: if (first_col)
                    case (plan)
                        DO_CR:   job <= READY;
                        DO_LF:   job <= NEWLINE;
                        default: job <= UP;
                    endcase
                UP:    if (first_row) job <= job_t'((plan == DO_CLEAR) ? FILL : DOWN);
                DOWN:  if (!step)     job <= RIGHT;
                RIGHT: if (!step)     job <= READY;
                COUNT: begin
                    p <= dec(p);
                    if (!step || p[7:1] == 7'd0) job <= READY;               // 参数是 0 或者没有写，都当作 1
                end
                TAB: if (!step || c8 == 3'd7) job <= READY;
                NEWLINE: begin
                    job <= READY;
                    if (last_row) begin                                      // 滚动：起点往后挪一行，新露出来的那一行擦干净
                        top   <= top + ((top[10:7] == 4'hf) ? 11'd128 : 11'd80);
                        whole <= 1'b0;
                        first <= row;
                        p     <= 8'h00;
                        plan  <= DO_GOTO;
                        job   <= FILL;
                    end
                end
                FILL: if (!step) begin                                       // 擦完了，走回原来的地方
                    plan <= DO_GOTO;
                    job  <= LEFT;
                end
                default: ;
            endcase

            // ── 处理一个字节 ──
            if (at_ready) begin
                have <= 1'b0;                // 串口一个字节要 6400 个周期，不会正好这时候又来一个
                case (st)
                    TEXT: begin
                        if (printable) begin
                            if (wrap) begin                                  // 上一行写满了：先换行，这个字节留到下次
                                have <= 1'b1;
                                wrap <= 1'b0;
                                plan <= DO_LF;
                                job  <= LEFT;
                            end else
                                wrap <= last_col;
                        end
                        case (ch)
                            8'h08: begin wrap <= 1'b0; p <= 8'h00; count_dir <= GO_L; job <= COUNT; end
                            8'h09: job <= TAB;
                            8'h0a: begin wrap <= 1'b0; plan <= DO_LF; job <= LEFT; end
                            8'h0d: begin wrap <= 1'b0; plan <= DO_CR; job <= LEFT; end
                            8'h1b: st <= ESC;
                            default: ;
                        endcase
                    end
                    ESC: begin
                        st <= TEXT;
                        {p, first, big, two, priv} <= '0;
                        pen_try <= pen;
                        case (ch)
                            "[":      st <= CSI;
                            "(", ")": st <= SKIP;                            // 换字符集：后面还跟着一个字母
                            "c": begin                                       // 全部复原，和刚上电一样
                                top       <= 11'd0;
                                cursor    <= 11'd0;
                                cursor_on <= 1'b1;
                                row       <= 8'h01;
                                col       <= 8'h01;
                                c8        <= 3'd0;
                                pen       <= PLAIN;
                                wrap      <= 1'b0;
                                whole     <= 1'b1;
                                job       <= FILL;
                            end
                            default: ;
                        endcase
                    end
                    CSI: begin
                        if (digit) begin
                            p   <= {p[3:0], ch[3:0]};
                            big <= big || (p[7:4] != 4'd0);
                        end else if (ch == ";") begin
                            first   <= big ? 8'h99 : p;                      // 三位数的行号、列号：反正超出屏幕了
                            p       <= 8'h00;
                            big     <= 1'b0;
                            two     <= 1'b1;
                            pen_try <= pen_new;
                        end else if (ch == "?") begin
                            priv <= 1'b1;
                        end else if (final_) begin
                            st <= TEXT;
                            if (priv) begin
                                if (p == 8'h25 && !big) cursor_on <= (ch == "h");
                            end else
                                case (ch)
                                    "A", "B", "C", "D": begin
                                        wrap      <= 1'b0;
                                        if (big) p <= 8'h99;
                                        count_dir <= dir_t'((ch == "A") ? GO_U : (ch == "B") ? GO_D : (ch == "C") ? GO_R : GO_L);
                                        job       <= COUNT;
                                    end
                                    "H", "f": begin
                                        wrap <= 1'b0;
                                        if (big) p <= 8'h99;
                                        if (!two) begin                      // 只有一个数：那是行号
                                            first <= big ? 8'h99 : p;
                                            p     <= 8'h00;
                                        end
                                        plan <= DO_GOTO;
                                        job  <= LEFT;
                                    end
                                    "J", "K": begin                          // 记住光标在哪里，擦完再回来
                                        first <= row;
                                        p     <= col;
                                        whole <= (ch == "J");
                                        plan  <= DO_CLEAR;
                                        job   <= job_t'((ch == "J" && p == 8'h02) ? LEFT : FILL);
                                    end
                                    "m": pen <= pen_new;
                                    "n": ask <= (p == 8'h06);
                                    default: ;
                                endcase
                        end else if (ch == 8'h1b) begin
                            st <= ESC;
                        end
                    end
                    default: st <= TEXT;                                     // SKIP
                endcase
            end
        end
    end
endmodule
