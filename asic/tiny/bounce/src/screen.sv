// 把几个零件拼成一幅画：背景上有一块招牌，每画完一幅挪一次位置，撞到边就换一种颜色。
module screen (
    input  logic       clk,
    input  logic       rst,
    input  logic [1:0] pattern,          // 背景：0 黑  1 棋盘  2 异或花纹  3 彩条
    input  logic [1:0] speed,            // 每幅走 1 – 4 个像素
    input  logic       pause,
    output logic       hsync,
    output logic       vsync,
    output logic [1:0] r,
    output logic [1:0] g,
    output logic [1:0] b
);
    localparam logic [9:0] LOGO_W = 10'd192;       // 24 列，每个点放大成 8×8 像素
    localparam logic [9:0] LOGO_H = 10'd56;

    logic [9:0] x, y;
    logic       visible, hs, vs;
    vga u_vga (.clk, .rst, .x, .y, .visible, .hsync (hs), .vsync (vs));

    // ── 招牌的位置 ──  在画面下面看不见的那几行里挪，一行走一步，速度几就走几步。这样画到一半时它不会动
    logic step;
    assign step = !pause && (x == 10'd0) && (y >= 10'd480) && (y <= 10'd480 + {8'd0, speed});

    logic [9:0] px, py;
    logic       hit_x, hit_y;
    bounce #(.LAST (10'd640 - LOGO_W), .START (10'd100)) u_px (.clk, .rst, .step, .pos (px), .hit (hit_x));
    bounce #(.LAST (10'd480 - LOGO_H), .START (10'd60))  u_py (.clk, .rst, .step, .pos (py), .hit (hit_y));

    // ── 颜色 ──  三位各管红、绿、蓝，撞一次加一；不许是 0，招牌不能是黑的
    logic [2:0] color;
    always_ff @(posedge clk) begin
        if (rst)                 color <= 3'd6;
        else if (hit_x || hit_y) color <= (color == 3'd7) ? 3'd1 : color + 3'd1;
    end

    // 背景自己也慢慢往左移：每幅一个像素
    logic [7:0] shift;
    always_ff @(posedge clk) begin
        if (rst)                                                 shift <= 8'd0;
        else if (!pause && x == 10'd0 && y == 10'd480)           shift <= shift + 8'd1;
    end

    // ── 这个像素画什么 ──
    logic [9:0] dx, dy;                            // 离招牌左上角多远；在它左边或上边时减出来是个很大的数
    logic       in_logo, dot;
    logic [7:0] bx;
    logic [7:4] mix;                               // 异或花纹只用高四位
    logic [5:0] back_rgb, rgb;                     // {红, 绿, 蓝}，各两位

    assign dx      = x - px;
    assign dy      = y - py;
    assign in_logo = (dx < LOGO_W) && (dy < LOGO_H);
    logo u_logo (.row (dy[5:3]), .col (dx[7:3]), .dot);

    assign bx  = x[7:0] + shift;
    assign mix = bx[7:4] ^ y[7:4];
    logic _unused;
    assign _unused = &{1'b0, bx[3:0]};             // 低四位只在加法的进位里用到
    always_comb begin
        case (pattern)
            2'd0:    back_rgb = 6'd0;
            2'd1:    back_rgb = (bx[5] ^ y[5]) ? 6'b00_01_01 : 6'b00_00_01;
            2'd2:    back_rgb = {1'b0, mix[7], 1'b0, mix[6], mix[5:4]};
            default: back_rgb = {{2{x[8]}}, {2{x[7]}}, {2{x[6]}}};
        endcase
        rgb = !visible         ? 6'd0 :            // 画面之外必须全黑，显示器拿这一段当黑色的基准
              (in_logo && dot) ? {{2{color[2]}}, {2{color[1]}}, {2{color[0]}}} : back_rgb;
    end

    // 所有输出都从触发器出来：引脚上没有毛刺，颜色和同步信号一起晚一个周期
    always_ff @(posedge clk) begin
        {r, g, b} <= rgb;
        hsync     <= hs;
        vsync     <= vs;
    end
endmodule
