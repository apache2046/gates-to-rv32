// video 的测试台：扮演一台显示器，只看 pix_ce、hsync、vsync、de、rgb 五样，自己数出每一行、每一帧的长短，
// 再把每个像素和“内存里那个字节查调色板”的结果比较。内存前面站着一个慢性子，随机拖延。
//   +frames=N  看几帧，默认 1。第 2 帧中途换 FRAME，第 3 帧中途让内存停一会儿
`timescale 1ns/1ps
module tb_video;
    localparam logic [31:0] RAM = 32'h8000_0000, FB0 = RAM, FB1 = RAM + 32'h1_3000;      // 两块画面，都按 64 字节对齐
    logic           clk = 1'b0, rst = 1'b1;
    logic           psel, penable, pwrite, pready, pslverr, irq;
    logic [31:0]    paddr, pwdata, prdata;
    logic [3:0]     pstrb;
    mbus_pkg::req_t m_req, z_req, r_req;
    mbus_pkg::rsp_t m_rsp, z_rsp, r_rsp;
    logic           pix_ce, hsync, vsync, de;
    logic [23:0]    rgb;
    always #5 clk = ~clk;

    apb_master m (.*);
    video #(.PIX_DIV(1)) dut (.*);
    mbus_watch #(.NAME("显示")) watch (.clk, .rst, .req(m_req), .rsp(m_rsp));
    logic block = 1'b0;                                                                   // 1：内存不收新的请求
    always_comb begin
        z_req         = m_req;
        z_req.a_valid = m_req.a_valid && !block;
        m_rsp         = z_rsp;
        m_rsp.a_ready = z_rsp.a_ready && !block;
    end
    mbus_lazy #(.PCT(50), .SEED(3)) z (.clk, .rst, .on(1'b1), .up_req(z_req), .up_rsp(z_rsp), .dn_req(r_req), .dn_rsp(r_rsp));
    mbus_ram  #(.WORDS(65536), .LATENCY(6)) ram (.clk, .rst, .req(r_req), .rsp(r_rsp));

    localparam logic [31:0] CTRL = 32'h0, FRAME = 32'h4, STATUS = 32'h8, PALETTE = 32'h400;
    logic [31:0] got;
    logic [23:0] colors [0:255];
    logic [31:0] shown = FB0;                              // 这一帧应当显示哪一块
    logic        check = 1'b1;                             // 内存停过的那一帧，画面本来就会花

    // ── 显示器 ──
    int   px = 0, line = 0, frame = 0;                     // 可见区域里的第几个像素、第几行；收全了几帧
    int   h_len = 0, h_low = 0, v_len = 0, v_low = 0, lit = 0;
    logic hs = 1'b1, vs = 1'b1, d = 1'b0, seen_h = 1'b0, seen_v = 1'b0;
    logic [7:0]  want;
    logic [31:0] at;
    always @(posedge clk) if (pix_ce) begin
        if (hs && !hsync) begin                            // hsync 落下：上一行到此为止
            if (seen_h && h_len != 800) $fatal(1, "FAIL  video：第 %0d 帧，一行是 %0d 个像素，应当是 800", frame + 1, h_len);
            if (seen_h && h_low != 96)  $fatal(1, "FAIL  video：hsync 低了 %0d 个像素，应当是 96", h_low);
            h_len = 0; h_low = 0; seen_h = 1'b1;
            v_len++;
        end
        h_len++;
        if (!hsync) h_low++;
        if (vs && !vsync) begin                            // vsync 落下：上一帧到此为止
            if (seen_v && v_len != 525)       $fatal(1, "FAIL  video：一帧是 %0d 行，应当是 525", v_len);
            if (seen_v && v_low != 2 * 800)   $fatal(1, "FAIL  video：vsync 低了 %0d 个像素，应当是两行，1600 个", v_low);
            if (seen_v && lit != 640 * 480)   $fatal(1, "FAIL  video：一帧里可见的像素有 %0d 个，应当是 %0d", lit, 640 * 480);
            if (lit > 0) begin
                frame++;
                if (check) $display("第 %0d 帧：%0d 个可见像素全部正确", frame, lit);
                else       $display("第 %0d 帧：内存停过，画面不核对", frame);
            end
            check = 1'b1;
            v_len = 0; v_low = 0; lit = 0; line = 0; seen_v = 1'b1;
        end
        if (!vsync) v_low++;
        if (de) begin
            lit++;
            at   = (shown - RAM) + 32'(320 * (line / 2) + px / 2);
            want = ram.mem[at[17:2]][8*at[1:0] +: 8];
            if (check && rgb !== colors[want])
                $fatal(1, "FAIL  video：第 %0d 帧，屏幕上 (%0d, %0d) 是 %h，应当是 %h", frame + 1, px, line, rgb, colors[want]);
            px++;
        end else if (rgb !== 24'd0) $fatal(1, "FAIL  video：消隐期间颜色是 %h，应当是 0", rgb);
        if (d && !de) begin
            if (px != 640) $fatal(1, "FAIL  video：这一行可见的有 %0d 个像素，应当是 640", px);
            px = 0; line++;
        end
        hs = hsync; vs = vsync; d = de;
    end

    int seed = 12, frames = 1;
    task automatic until_line(input int f, input int l);
        while (!(frame == f && line == l)) @(negedge clk);
    endtask
    initial begin
        void'($value$plusargs("frames=%d", frames));
        $dumpfile("build/video.vcd");
        $dumpvars(0, dut);
        $dumpoff;                                          // 一整帧的波形有一百多兆，只留要看的那几行
        for (int i = 0; i < 65536; i++) ram.mem[i] = $random(seed);
        repeat (4) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        for (int i = 0; i < 256; i++) begin colors[i] = 24'($random(seed)); m.wr(PALETTE + 32'(4 * i), {8'd0, colors[i]}); end
        m.wr(FRAME, FB0); m.wr(CTRL, 32'd3);
        m.rd(STATUS, got);
        if (got !== 32'd1) $fatal(1, "FAIL  video：刚打开，应当在消隐里：STATUS = %h", got);
        while (!(dut.y == 10'd523 && dut.x == 10'd0)) @(negedge clk);
        $dumpon;
        while (!(dut.y == 10'd6 && dut.x == 10'd100)) @(negedge clk);
        $dumpoff;
        if (irq !== 1'b0) $fatal(1, "FAIL  video：还没有扫完一帧，不该有中断");
        until_line(0, 480);
        repeat (170) @(negedge clk);                       // 最后一行可见的部分结束，还有 160 个像素的水平消隐
        if (irq !== 1'b1) $fatal(1, "FAIL  video：进入垂直消隐，应当有中断");
        m.wr(STATUS, 32'd2); m.rd(STATUS, got);
        if (got !== 32'h0001_0001) $fatal(1, "FAIL  video：STATUS = %h，应当是 00010001（第 1 帧，在消隐里，没有迟到）", got);
        if (frames >= 2) begin
            until_line(1, 200); m.wr(FRAME, FB1);              // 中途换：这一帧还要是旧的
            until_line(1, 480); shown = FB1;
        end
        if (frames >= 3) begin
            until_line(2, 100); check = 1'b0; block = 1'b1;   // 内存停 5 行
            until_line(2, 105); block = 1'b0;
            until_line(2, 480);
            m.rd(STATUS, got);
            if (got[2] !== 1'b1) $fatal(1, "FAIL  video：有一行没有及时取到，LATE 应当是 1");
            m.wr(STATUS, 32'd4);
        end
        until_line(frames, 0);
        $display("PASS  video：%0d 帧", frame);
        $finish;
    end
    initial begin
        #60_000_000;
        $fatal(1, "FAIL  video：等太久了");
    end
endmodule
