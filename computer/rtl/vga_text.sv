// 字符画面：把 80 × 25 个字符按 640 × 480 的时序一行一行扫出去，一个时钟周期一个像素（25 MHz）。
//
//   字符内存 ──► 字库 ──► 移位寄存器 ──► 颜色
//   每 8 个周期取一次字符，用“字符的编码 + 这是字的第几行”去查字库，得到 8 个点，再一个周期送出去一个。
//
// 25 行字、每行 16 条扫描线，一共 400 条，下面和上面各空 40 条。扫描线从第一行字的第一条数起，
// 所以上边的空白排在垂直消隐的后面：0 – 399 字，400 – 439 空白，450、451 场同步，485 – 524 空白。
//
// 字符内存是一个圈：2000 个格子，第 0 行字从 top 指的那一格开始，走到 1999 就回到 0。滚动一行只要把 top 加 80。
module vga_text (
    input  logic        clk,
    input  logic        rst,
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
    assign font_addr = {cell_[6:0], y[3:0]};
    always_ff @(posedge clk) begin
        dots <= {dots[6:0], 1'b0};
        if (phase == 3'd2) begin
            dots  <= font_bits ^ {8{hit}};
            color <= cell_[15:8];
            show  <= in_cells;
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
