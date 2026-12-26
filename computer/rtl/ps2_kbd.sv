// PS/2 键盘：听两根线，把按键变成字节，和从终端敲进来的一模一样。
//
// 线上：时钟和数据都由键盘给，10 – 16.7 kHz。每次 11 位：起始位 0，8 个数据位（低位先走），奇校验，停止位 1；
//   数据在时钟下降沿的前后都稳定。时钟线长、边沿慢，会有毛刺，所以先滤波：连着 4 次采样（5 微秒）都一样才算数。
//   一帧收到一半没了下文（接触不良，或者插键盘的那一下）：等 0.33 毫秒，从头再来，不然后面的每一帧都会错位。
// 扫描码（第 2 套）：按下送一个字节，松开先送 F0 再送它；方向键那几个前面再加一个 E0。一直按着，键盘自己会重复送。
// 变成什么字节，查 keys.hex（由 keys.txt 生成）。Shift、Ctrl、Caps Lock 在这里处理，不查表。
module ps2_kbd #(
    parameter KEYS = ""
) (
    input  logic       clk,                  // 25 MHz
    input  logic       rst,
    input  logic       ps2_clk,
    input  logic       ps2_dat,
    // 送出去的字节
    output logic       valid,
    output logic [7:0] data,
    input  logic       ready,
    output logic       bad                   // 高一个周期：收到一帧坏的，扔掉了
);
    // ── 同步、滤波，找时钟的下降沿 ──
    logic [1:0] c_s, d_s;
    logic [4:0] div;
    logic [3:0] hist;
    logic       sample, level, fall;
    assign sample = (div == 5'd0);           // 每 1.28 微秒看一次
    assign fall   = sample && level && hist == 4'h0;
    always_ff @(posedge clk) begin
        c_s <= {c_s[0], ps2_clk};
        d_s <= {d_s[0], ps2_dat};
        div <= rst ? 5'd0 : div + 5'd1;
        if (sample) hist <= {hist[2:0], c_s[1]};
        if (rst || (sample && hist == 4'hf)) level <= 1'b1;
        else if (fall)                       level <= 1'b0;
    end

    // ── 收 11 位 ──
    logic [10:0] sh;                         // 收满以后：停止位、校验位、8 个数据位、起始位
    logic [3:0]  n;
    logic [7:0]  quiet;                      // 多久没有下降沿了
    logic        full, good;
    always_ff @(posedge clk) begin
        full <= fall && (n == 4'd10);
        if (fall)                              sh <= {d_s[1], sh[10:1]};
        if (rst || fall)                       quiet <= 8'd0;
        else if (sample && quiet != 8'hff)     quiet <= quiet + 8'd1;
        if (rst)                               n <= 4'd0;
        else if (fall)                         n <= (n == 4'd10) ? 4'd0 : n + 4'd1;
        else if (quiet == 8'hff)               n <= 4'd0;
    end
    assign good = sh[10] && !sh[0] && (^sh[9:1]);        // 奇校验：9 位里 1 的个数是奇数
    assign bad  = full && !good;

    // ── 是哪个键，按下还是松开 ──
    logic [7:0] code;
    logic       up, ext;                     // 刚收到过 F0；E0
    logic       shift_l, shift_r, ctrl, caps, caps_held;
    logic       key;                         // 一个普通的键按下了
    assign code = sh[8:1];
    assign key  = full && good && !up && !code[7] && !(code == 8'h12 || code == 8'h59 || code == 8'h14 || code == 8'h58);
    always_ff @(posedge clk) begin
        if (rst) begin
            {up, ext, shift_l, shift_r, ctrl, caps, caps_held} <= '0;
        end else if (full) begin
            up  <= good && code == 8'hf0;
            ext <= good && (code == 8'he0 || (ext && code == 8'hf0));
            if (good)
                case (code)
                    8'h12: if (!ext) shift_l <= !up;     // 前面带 E0 的“12”是假的 Shift：有些键盘按方向键时会送它
                    8'h59: shift_r <= !up;
                    8'h14: ctrl    <= !up;               // 左右两个 Ctrl 不分
                    8'h58: begin                         // 按住不放也会重复送，只在第一次翻转
                        caps_held <= !up;
                        if (!up && !caps_held) caps <= !caps;
                    end
                    default: ;
                endcase
        end
    end

    // ── 查表，再一个字节一个字节地送出去 ──
    typedef enum logic [2:0] {IDLE, LOOK, FIRST, BRACKET, LETTER, TILDE} state_t;
    state_t     state;
    logic [7:0] t;                           // 表里查到的，含义见 keys.py
    logic [8:0] at;
    logic       letter;
    rom8 #(.DEPTH(512), .INIT(KEYS)) u_keys (.clk, .addr(at), .data(t));
    assign letter = t[6] && t[4:0] >= 5'd1 && t[4:0] <= 5'd26;
    assign valid  = (state == FIRST && t != 8'd0) || (state == BRACKET) || (state == LETTER) || (state == TILDE);
    always_comb begin
        case (state)
            FIRST:   data = t[7] ? 8'h1b : (ctrl && t[6]) ? {3'b000, t[4:0]} : {t[7:6], t[5] ^ (caps && letter), t[4:0]};
            BRACKET: data = "[";
            LETTER:  data = {1'b0, t[6:0]};
            default: data = "~";
        endcase
    end
    always_ff @(posedge clk) begin
        if (rst) begin
            state <= IDLE;
            at    <= 9'd0;
        end else
            case (state)
                IDLE: if (key) begin         // 上一个还没有送完就又来一个：不要了。人手没有这么快
                    at    <= {ext, shift_l || shift_r, code[6:0]};
                    state <= LOOK;
                end
                LOOK:    state <= FIRST;
                FIRST: begin
                    if (t == 8'd0)   state <= IDLE;
                    else if (ready)  state <= state_t'(t[7] ? BRACKET : IDLE);
                end
                BRACKET: if (ready)  state <= LETTER;
                LETTER:  if (ready)  state <= state_t'((t[6:4] == 3'd3) ? TILDE : IDLE);
                default: if (ready)  state <= IDLE;
            endcase
    end
endmodule
