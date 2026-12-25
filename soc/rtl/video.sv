// 显示控制器：内存里 320 × 240 个字节的画面，每个字节查一次调色板变成颜色，横竖各放大一倍，按 640 × 480 的时序送出去。
//   0x00  CTRL    第 0 位 EN：开始显示；第 1 位 IE：每次进入垂直消隐就中断
//   0x04  FRAME   画面在内存里的起点，64 的倍数。随时可以写，下一次进入垂直消隐时才换上，所以一帧里不会半新半旧
//   0x08  STATUS  第 0 位 VBLANK：现在在垂直消隐里；第 1 位 IP：进入过垂直消隐，写 1 清掉；
//                 第 2 位 LATE：有一行没有及时取到，写 1 清掉；第 31 – 16 位：已经送完多少帧
//   0x400 – 0x7fc PALETTE  256 个颜色，每个 0xRRGGBB，只写
// 像素 (x, y) 是 FRAME + 320 × y + x 那个字节。每 PIX_DIV 个时钟周期送一个像素。
module video #(
    parameter int PIX_DIV = 2                        // 50 MHz ÷ 2 = 25 MHz；标准是 25.175 MHz，显示器认得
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
    // mbus 主设备
    output mbus_pkg::req_t m_req,
    input  mbus_pkg::rsp_t m_rsp,
    // 显示器
    output logic        pix_ce,                      // 这个周期送出一个新像素
    output logic        hsync,
    output logic        vsync,
    output logic        de,                          // 在可见区域里
    output logic [23:0] rgb,
    output logic        irq
);
    // 640 × 480 @ 60 Hz 的时序，单位是像素和行：可见 → 前肩 → 同步 → 后肩
    localparam logic [9:0] H_SHOW = 10'd640, H_SYNC = 10'd656, H_BACK = 10'd752, H_ALL = 10'd800;
    localparam logic [9:0] V_SHOW = 10'd480, V_SYNC = 10'd490, V_BACK = 10'd492, V_ALL = 10'd525;

    // ── 寄存器 ──
    logic        wr, en, ie, ip, late;
    logic [9:0]  a;
    logic [31:6] fb, fb_now;                       // 软件写的起点；这一帧正在用的起点
    logic [15:0] frames;
    logic        frame_end, miss;                    // 可见的最后一行刚刚扫完；该显示的那一行还没有取完
    assign pready  = 1'b1;
    assign pslverr = 1'b0;
    assign a       = paddr[11:2];
    assign wr      = psel && penable && pwrite && (pstrb == 4'hf);
    always_ff @(posedge clk) begin
        if (rst) begin
            en     <= 1'b0;
            ie     <= 1'b0;
            ip     <= 1'b0;
            late   <= 1'b0;
            fb   <= 26'd0;
            frames <= 16'd0;
        end else begin
            if (wr && a == 10'd0) {ie, en} <= pwdata[1:0];
            if (wr && a == 10'd1) fb     <= pwdata[31:6];
            if (wr && a == 10'd2) begin
                if (pwdata[1]) ip   <= 1'b0;
                if (pwdata[2]) late <= 1'b0;
            end
            if (frame_end) begin                     // 写在后面：清的同时又来一次，记下新的
                ip     <= 1'b1;
                frames <= frames + 16'd1;
            end
            if (miss) late <= 1'b1;
        end
    end
    assign irq = ie && ip;

    // ── 扫描：x 走完一行，y 加 1。没有打开的时候停在垂直消隐的开头 ──
    logic [9:0] x, y;
    logic [3:0] div;
    logic       ce, line_end;
    assign ce        = en && (div == 4'(PIX_DIV - 1));
    assign line_end  = ce && (x == H_ALL - 10'd1);
    assign frame_end = line_end && (y == V_SHOW - 10'd1);
    always_ff @(posedge clk) begin
        if (rst || !en) begin
            div      <= 4'd0;
            x        <= 10'd0;
            y        <= V_SHOW;
            fb_now <= fb;
        end else begin
            div <= ce ? 4'd0 : div + 4'd1;
            if (ce) x <= line_end ? 10'd0 : x + 10'd1;
            if (line_end) y <= (y == V_ALL - 10'd1) ? 10'd0 : y + 10'd1;
            if (frame_end) fb_now <= fb;
        end
    end

    // ── 取数：总是比显示早一行（画面的一行占屏幕上两行）。缓冲有两半，一半正在显示，另一半正在装 ──
    logic [7:0]  row;                                // 下一个要取的是第几行
    logic        busy, asking, need;                 // 正在取一行；请求举着；该开始取下一行了
    logic [2:0]  burst;                              // 这一行的第几次 burst，一共 5 次，每次 16 个字
    logic [3:0]  beat;
    logic [31:6] ptr;                                // 下一次 burst 的地址
    logic [31:0] lines [0:255];                      // 两半，各 80 个字（占用 128 的位置，地址拼起来就行）
    logic        got;
    assign need = ce && (x == 10'd0) && ((y == V_ALL - 10'd2) || (y < V_SHOW - 10'd2 && !y[0]));
    assign miss = ce && (x == 10'd0) && (y < V_SHOW) && !y[0] && (busy || row != y[8:1] + 8'd1);
    assign got  = m_rsp.r_valid && busy;
    always_comb begin
        m_req         = '0;
        m_req.a_valid = asking;
        m_req.a_addr  = {ptr, 6'd0};
        m_req.a_len   = 8'd15;
        m_req.r_ready = 1'b1;
    end
    always_ff @(posedge clk) begin
        if (rst) begin
            busy   <= 1'b0;
            asking <= 1'b0;
            burst  <= 3'd0;
            beat   <= 4'd0;
            row    <= 8'd0;
            ptr    <= 26'd0;
        end else begin
            if (asking && m_rsp.a_ready) asking <= 1'b0;
            if (got) begin
                beat <= beat + 4'd1;
                if (m_rsp.r_last) begin
                    ptr   <= ptr + 26'd1;
                    burst <= burst + 3'd1;
                    if (burst == 3'd4) begin
                        busy  <= 1'b0;
                        burst <= 3'd0;
                        row   <= row + 8'd1;
                    end else begin
                        asking <= 1'b1;
                    end
                end
            end else if (!busy) begin
                if (y >= V_SHOW && y != V_ALL - 10'd2 && y != V_ALL - 10'd1) begin     // 消隐期间：回到第 0 行
                    row <= 8'd0;
                    ptr <= fb_now;
                end
                if (need) begin
                    busy   <= 1'b1;
                    asking <= 1'b1;
                end
            end
        end
    end
    always_ff @(posedge clk) if (got) lines[{row[0], burst, beat}] <= m_rsp.r_data;

    // ── 像素流水线，三级：读行缓冲 → 读调色板 → 输出。同步信号跟着一起走三级 ──
    logic [31:0] word;
    logic [1:0]  pick;
    logic [23:0] palette [0:255];
    logic [23:0] color;
    logic [2:0]  t1, t2;                             // {hsync, vsync, de}
    always_ff @(posedge clk) begin
        if (wr && a[9:8] == 2'b01) palette[a[7:0]] <= pwdata[23:0];
        if (ce) begin
            word  <= lines[{y[1], x[9:3]}];          // 横向放大一倍：x[9:1] 是第几个像素，4 个像素一个字
            pick  <= x[2:1];
            color <= palette[word[8*pick +: 8]];
            rgb   <= t2[0] ? color : 24'd0;          // 消隐期间必须是黑的，显示器拿它当基准
        end
        if (rst || !en) begin
            t1                  <= 3'b110;
            t2                  <= 3'b110;
            {hsync, vsync, de}  <= 3'b110;
            pix_ce              <= 1'b0;
        end else begin
            pix_ce <= ce;
            if (ce) begin                            // 这种模式的两个同步信号都是低电平有效
                t1 <= {!(x >= H_SYNC && x < H_BACK), !(y >= V_SYNC && y < V_BACK), x < H_SHOW && y < V_SHOW};
                t2 <= t1;
                {hsync, vsync, de} <= t2;
            end
        end
    end

    always_comb begin
        case (a)
            10'd0:   prdata = {30'd0, ie, en};
            10'd1:   prdata = {fb, 6'd0};
            10'd2:   prdata = {frames, 13'd0, late, ip, y >= V_SHOW};
            default: prdata = 32'd0;
        endcase
    end

    logic unused;                                    // 读错了也照样显示：屏幕上会看得出来
    assign unused = &{1'b0, paddr[31:12], paddr[1:0], m_rsp.w_ready, m_rsp.r_err};
endmodule
