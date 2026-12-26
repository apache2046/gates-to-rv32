// 练习 ps2：键盘的接收器。后一半（扫描码变成字节）已经写好，不用改；你写前一半：把两根线上的东西变成一个一个的扫描码。
//
// 规格（线上是什么样子，见网页“十一位的键盘”一节）
//   输入  ps2_clk、ps2_dat 和 clk 没有任何关系：先过两级触发器
//   毛刺  时钟线上会有 3 微秒以内的毛刺，不许当成下降沿。真的半个周期至少 10 微秒（测试台把键盘调快了四倍）
//   一帧  11 位，每一位在 ps2_clk 的下降沿收：起始位 0，8 个数据位（低位先到），奇校验，停止位 1
//   full  收满 11 位以后高一个周期；这时 sh[10:0] 是收到的 11 位，先到的在低位：sh[0] 起始位，sh[8:1] 数据，sh[9] 校验，sh[10] 停止位
//   good  这一帧没有坏：起始位是 0，停止位是 1，9 位里 1 的个数是奇数
//   bad   full 而且不 good：高一个周期。坏的帧就这样扔掉
//   断线  收到一半没了下文，等 0.2 – 0.4 毫秒就当这一帧作废，下一个下降沿算新的一帧的第一位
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
    // ── 你的接收器 ── 要给出 sh、full、good、bad
    logic [10:0] sh;
    logic        full, good;

    // 在这里写。现在它什么也收不到
    assign sh   = 11'd0;
    assign full = 1'b0;
    assign good = sh[10] && !sh[0] && (^sh[9:1]);
    assign bad  = full && !good;
    logic unused;
    assign unused = &{1'b0, ps2_clk, ps2_dat};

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
