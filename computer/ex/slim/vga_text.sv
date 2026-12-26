// 练习 slim：这个状态行是对的，make ex-status 能通过。可是它太胖，放进 FPGA 就装不下了。改它，让整台机器重新装得下、跑得够快。
//
// 规格
//   功能  和练习 status 一样，一个字也不差
//   大小  变体 F 整个装进 iCE40UP5K：5280 个逻辑单元，还要布得通
//   速度  两个时钟都够快：像素 25 MHz，处理器 12.5 MHz
// 你写的 ex/status/vga_text.sv 要是装得下，抄过来就算过了
module status_line #(
    parameter int CLK_HZ = 25_000_000
) (
    input  logic       clk,
    input  logic       rst,
    input  logic       caps,                 // Caps Lock 开着
    input  logic [6:0] col,                  // 问第几列，0 – 79
    output logic [6:0] ch                    // 那一列是什么字符，当时就要答
);
    // 数总共过了多少秒，要显示的时候再算出时、分、秒
    logic [31:0] n, total;
    always_ff @(posedge clk) begin
        if (n == CLK_HZ - 1) begin
            n     <= 32'd0;
            total <= (total == 32'd35999) ? 32'd0 : total + 32'd1;
        end else
            n <= n + 32'd1;
        if (rst) {n, total} <= '0;
    end
    logic [31:0] h, m, s;
    assign h = total / 32'd3600;
    assign m = total / 32'd60 % 32'd60;
    assign s = total % 32'd60;
    function automatic logic [6:0] digit(input logic [31:0] v);
        digit = 7'h30 + 7'(v);
    endfunction
    always_comb
        case (col)
            7'd2:       ch = "U";
            7'd3:       ch = "P";
            7'd5:       ch = digit(h);
            7'd6, 7'd9: ch = ":";
            7'd7:       ch = digit(m / 32'd10);
            7'd8:       ch = digit(m % 32'd10);
            7'd10:      ch = digit(s / 32'd10);
            7'd11:      ch = digit(s % 32'd10);
            7'd73:      ch = caps ? "C" : " ";
            7'd74:      ch = caps ? "A" : " ";
            7'd75:      ch = caps ? "P" : " ";
            7'd76:      ch = caps ? "S" : " ";
            default:    ch = " ";
        endcase
endmodule

module vga_text (
    input  logic        clk,
    input  logic        rst,
    input  logic        caps,                // Caps Lock 开着
    // 字符内存的读口。每 8 个周期里这里只用前三个，剩下的借给别人
    output logic [2:0]  phase,
    output logic [10:0] addr,
    input  logic [15:0] cell_,               // 上个周期读的那一格：高 8 位颜色，低 8 位字符
    // 字库的读口，也是同步读
    output logic [10:0] font_addr,
    input  logic [7:0]  font_bits,
    // 终端的状态
    input  logic [10:0] top,                 // 画面从哪一格开始
    input  logic [10:0] cursor,              // 光标在哪一格
    input  logic        cursor_on,
    // 显示器
    output logic        hs,                  // 这种模式的两个同步信号都是低有效
    output logic        vs,
    output logic [1:0]  r,
    output logic [1:0]  g,
    output logic [1:0]  b
);
    // ── 扫到哪里了 ──
    logic [9:0] x, y;
    logic       line_end, text_y;
    assign line_end = (x == 10'd799);
    assign text_y   = (y < 10'd400);
    assign phase    = x[2:0];
    always_ff @(posedge clk) begin
        if (rst) begin
            x <= 10'd0;
            y <= 10'd400;                    // 从空白开始：top 还没有取过来
        end else begin
            x <= line_end ? 10'd0 : x + 10'd1;
            if (line_end) y <= (y == 10'd524) ? 10'd0 : y + 10'd1;
        end
    end

    // ── 取哪一格 ── base 是这一行字的第一格，它的 16 条扫描线都从那里数起。扫完最后一条，ptr 正好停在下一行字的开头
    logic [10:0] base, ptr;
    logic        in_cells;
    assign in_cells = text_y && (x < 10'd640);
    assign addr     = ptr;
    always_ff @(posedge clk) begin
        if (in_cells && phase == 3'd2) ptr <= (ptr == 11'd1999) ? 11'd0 : ptr + 11'd1;
        if (x == 10'd700) begin
            if (text_y && y[3:0] == 4'd15) base <= ptr;
            else                           ptr  <= base;
        end
        if (y[9] || y[8:6] == 3'd7) base <= top;             // 只在 448 行以后换：一帧里不会半新半旧
    end

    // ── 光标：反色的一块，一秒闪两次 ──
    logic [4:0] frames;
    logic       hit;
    always_ff @(posedge clk) begin
        if (rst)                              frames <= 5'd0;
        else if (line_end && y == 10'd450)    frames <= frames + 5'd1;
        hit <= (ptr == cursor) && cursor_on && !frames[4];
    end

    // ── phase 0 读字符，1 读字库，2 装进移位寄存器。于是第 k 个字的第一个点在 x = 8k + 3 时走到移位寄存器的头上 ──
    logic [7:0] dots, color;
    logic       show;
    logic       bar;                         // 正在扫状态行的 16 条线
    logic [6:0] said;
    assign bar       = (y >= 10'd412) && (y < 10'd428);
    // 412 的低四位是 12，加 4 正好从 0 数起
    assign font_addr = bar ? {said, y[3:0] + 4'd4} : {cell_[6:0], y[3:0]};
    status_line u_status (.clk, .rst, .caps, .col(x[9:3]), .ch(said));
    always_ff @(posedge clk) begin
        dots <= {dots[6:0], 1'b0};
        if (phase == 3'd2) begin
            // 黑边里 ptr 停在下一行的开头，那里也许正好是光标，所以不反色
            dots  <= font_bits ^ {8{hit && text_y}};
            color <= bar ? 8'h47 : cell_[15:8];      // 蓝底白字
            show  <= (text_y || bar) && (x < 10'd640);
        end
    end

    // ── 颜色：4 位，次序和终端的转义序列相同：0 黑 1 红 2 绿 3 黄 4 蓝 5 品红 6 青 7 白，加 8 是“加亮” ──
    // 每种原色两位：本色 2/3 亮，加亮再添 1/3。只有不加亮的黄例外，绿色减半，成了棕色：老显示器就是这样
    logic [3:0] c;
    assign c = dots[7] ? color[3:0] : color[7:4];
    always_ff @(posedge clk) begin
        hs <= rst || !(x >= 10'd659 && x < 10'd755);         // 像素晚了 4 个周期，同步也跟着晚 4 个（一个算在这级触发器上）
        vs <= rst || !(y == 10'd450 || y == 10'd451);
        r  <= show ? {c[0], c[3]} : 2'd0;
        g  <= show ? {c[1] && c != 4'd3, c[3] || c == 4'd3} : 2'd0;
        b  <= show ? {c[2], c[3]} : 2'd0;
    end

    logic unused;                                            // 字符的最高位没有用处：字库只有 128 个字
    assign unused = cell_[7];
endmodule
