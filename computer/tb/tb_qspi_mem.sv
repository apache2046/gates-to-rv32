// qspi_mem 的测试台。一头是一个按规矩办事、但是会故意磨蹭的 mbus 主设备，另一头是两片挑剔的存储器。
//   ① 开机：等够时间，复位，切到 QPI          ② 量一量：读写各要几个周期
//   ③ flash 窗口：随机地址，接着读不许重发命令   ④ PSRAM：随机读写，自己记账，字节使能随便给，拍数到 256
//   ⑤ 原样交换：读 flash 的 ID，擦一个扇区，写一页，再从窗口读回来     ⑥ 正做到一半，按下复位键
// 时序、协议、片选低多久，由两片存储器的模型自己检查（sim/parts/）。
//   +mhz=12 换成 12.5 MHz，默认 25 MHz        +n=次数        +wave=文件 写波形，加 +all 全部写，不只是头 200 微秒
`timescale 1ns/1ps
module tb_qspi_mem;
    logic           clk = 1'b0, rst = 1'b1, vcc = 1'b0;
    mbus_pkg::req_t req;
    mbus_pkg::rsp_t rsp;
    logic           sck;
    logic [1:0]     cs_n;
    logic [3:0]     io_o, io_oe, io_i;
    int             mhz, count;
    realtime        half = 20.0;
    always #(half) clk = ~clk;

    mbus_master #(.NAME("主设备"), .SEED(5)) m (.clk, .rst, .req, .rsp);
    mbus_watch  #(.NAME("qspi")) watch (.clk, .rst, .req, .rsp);
    qspi_mem dut (.clk, .rst, .req, .rsp, .sck, .cs_n, .io_o, .io_oe, .io_i);

    // ── 引脚和走线：出去 6 ns，进来 3 ns；几根线快慢不一 ──
    wire        #(6.0) w_sck   = sck;
    wire        #(6.5) w_fcs_n = cs_n[0];
    wire        #(5.5) w_rcs_n = cs_n[1];
    wire  [3:0] #(5.0) w_o     = io_o;
    wire  [3:0] #(5.0) w_oe    = io_oe;
    wire  [3:0] bus;
    for (genvar i = 0; i < 4; i++) begin : g_pin
        assign bus[i] = w_oe[i] ? w_o[i] : 1'bz;
    end
    pullup (bus[2]);
    pullup (bus[3]);
    assign #(3.0) io_i = bus;

    flash_w25q128 #(.WORDS(32768)) u2 (
        .p1_cs_n(w_fcs_n), .p2_do_io1(bus[1]), .p3_wp_n_io2(bus[2]), .p4_gnd(1'b0),
        .p5_di_io0(bus[0]), .p6_clk(w_sck), .p7_hold_n_io3(bus[3]), .p8_vcc(vcc)
    );
    psram_aps6404l u3 (
        .p1_ce_n(w_rcs_n), .p2_so_sio1(bus[1]), .p3_sio2(bus[2]), .p4_vss(1'b0),
        .p5_si_sio0(bus[0]), .p6_clk(w_sck), .p7_sio3(bus[3]), .p8_vdd(vcc)
    );
    always @(w_oe or u2.oe or u3.oe or vcc)
        if (vcc && ((w_oe & u2.oe) !== 4'd0 || (w_oe & u3.oe) !== 4'd0 || (u2.oe & u3.oe) !== 4'd0))
            $fatal(1, "FAIL  qspi_mem：%0t，同一根线上有两边在推", $realtime);
    always @(negedge w_fcs_n or negedge w_rcs_n)
        if (!w_fcs_n && !w_rcs_n) $fatal(1, "FAIL  qspi_mem：%0t，两片存储器同时被选中", $realtime);

    localparam logic [31:0] FLASH = 32'h2000_0000, RAW = 32'h2800_0000, PSRAM = 32'h3000_0000;

    task automatic flash_read(input logic [23:0] at, input int beats);
        m.read(FLASH + 32'(at), beats);
        if (m.errs != 0) $fatal(1, "FAIL  qspi_mem：读 flash 的 %h 报错", at);
        for (int i = 0; i < beats; i++)
            if (m.rbuf[i] !== u2.mem[(at >> 2) + i])
                $fatal(1, "FAIL  qspi_mem：%0t，读 flash 的 %h：得到 %h，应当是 %h", $realtime, at + 24'(4*i), m.rbuf[i], u2.mem[(at >> 2) + i]);
    endtask

    // ── 原样交换：把一个字节的 8 位摊到八个 4 位上：IO0 是数据，IO2、IO3 保持 1 ──
    logic [7:0] got;
    task automatic spi(input logic [7:0] x, input logic last);
        logic [31:0] w;
        for (int i = 0; i < 8; i++) w[4*(i ^ 1) +: 4] = {3'b110, x[7 - i]};
        m.wbuf[0] = w; m.sbuf[0] = 4'hf;
        m.write(RAW + (last ? 32'd4 : 32'd0), 1);
        m.read(RAW, 1);
        for (int i = 0; i < 8; i++) got[7 - i] = m.rbuf[0][4*(i ^ 1) + 1];
    endtask
    task automatic wait_ready();
        do begin spi(8'h05, 1'b0); spi(8'hff, 1'b1); end while (got[0]);
    endtask

    string       wave = "";
    int          seed = 77, n, first, burst, again, beats;
    logic [23:0] at;
    logic [7:0]  id [0:2];
    task automatic measure(input logic [31:0] a, input int len, output int cycles);
        repeat (4) @(posedge clk);
        m.read(a, len);
        cycles = m.t_last - m.t_req;
    endtask

    initial begin
        if ($value$plusargs("wave=%s", wave)) begin
            $dumpfile(wave);
            $dumpvars(0, tb_qspi_mem);
        end
        if (!$value$plusargs("mhz=%d", mhz)) mhz = 25;
        if (mhz == 12) half = 40.0;
        if (!$value$plusargs("n=%d", count)) count = 400;
        #1000 vcc = 1'b1;                             // 电源先好；复位再撑一会儿
        #1000 for (int i = 0; i < 32768; i++) u2.mem[i] = $random(seed);
        u2.asleep = 1'b1;                             // FPGA 装完位流，最后一句话是 B9：flash 睡着了
        repeat (4) @(posedge clk);
        @(negedge clk) rst = 1'b0;

        // ── ① 开机 ── 第一次访问会一直等到两片存储器都准备好
        flash_read(24'h000100, 1);
        if (!u3.qpi || !u3.was_reset) $fatal(1, "FAIL  qspi_mem：PSRAM 没有复位，或者没有进入 QPI");
        $display("开机：第 %0d 个周期做完第一次访问", m.t_last);

        // ── ② 量一量。间隔几个周期再来，省得把上一次的收尾算进去 ──
        measure(FLASH + 32'h200, 1, first); measure(FLASH + 32'h204, 1, again); measure(FLASH + 32'h300, 4, burst);
        $display("flash 读：一个字 %0d 个周期，接着读下一个字 %0d 个，四个字 %0d 个", first, again, burst);
        m.fill(16, 1'b0); m.write(PSRAM, 16);
        measure(PSRAM, 1, first); measure(PSRAM, 4, burst);  measure(PSRAM, 16, again);
        $display("PSRAM 读：一个字 %0d 个周期，四个字 %0d 个，十六个字 %0d 个", first, burst, again);
        repeat (4) @(posedge clk); m.fill(4, 1'b0);
        m.write(PSRAM, 4);
        $display("PSRAM 写：四个字 %0d 个周期", m.t_last - m.t_req);
        if (wave.len() != 0 && !$test$plusargs("all")) $dumpoff;

        // ── ③ flash 窗口 ──
        n = u2.commands;
        flash_read(24'h000400, 1);
        for (int i = 1; i < 40; i++) flash_read(24'h000400 + 24'(4*i), 1);
        flash_read(24'h0004a0, 8); flash_read(24'h0004c0, 16);
        if (u2.commands != n + 1) $fatal(1, "FAIL  qspi_mem：一直接着读，只该有 1 条命令，flash 收到了 %0d 条", u2.commands - n);
        m.messy = 1'b1;
        at = 24'd0;
        for (int s = 0; s <= 60; s += 30) begin
            m.stall = s;
            repeat (count / 2) begin
                beats = 1 << ($unsigned($random(seed)) % 6);
                if ($random(seed) & 1) at = 24'($unsigned($random(seed)) % 120000);
                at = at & ~24'(4 * beats - 1);
                flash_read(at, beats);
                at = at + 24'(4 * beats);
                if ($unsigned($random(seed)) % 8 == 0) begin        // 中间插一次 PSRAM，两边谁也不许弄坏谁
                    m.fill(2, 1'b0); m.write(PSRAM + 32'h7f_ff00, 2); m.read(PSRAM + 32'h7f_ff00, 2);
                    if (m.rbuf[0] !== m.wbuf[0] || m.rbuf[1] !== m.wbuf[1]) $fatal(1, "FAIL  qspi_mem：PSRAM 读回来的不对");
                end
                if ($unsigned($random(seed)) % 16 == 0) begin
                    m.fill(beats, 1'b0); m.write(FLASH + 32'(at), beats);
                    if (m.errs != 1) $fatal(1, "FAIL  qspi_mem：写 flash 应当报错");
                end
            end
        end

        // ── ④ PSRAM ── 两段内存，一段跨着 1 KiB 的页，一段在别处
        m.nwin = 2;
        m.win[0] = PSRAM + 32'h0000_0380;
        m.win[1] = PSRAM + 32'h0012_3400;
        for (int s = 0; s <= 90; s += 30) begin
            m.stall = s;
            m.traffic(count);
        end
        m.stall = 0;
        for (int k = 0; k < 6; k++) begin             // 长的 burst：中间一定要放开几次
            m.stall = 10 * k;
            m.fill(256, 1'b0); m.write(PSRAM + 32'h0010_0000, 256); m.read(PSRAM + 32'h0010_0000, 256);
            for (int i = 0; i < 256; i++)
                if (m.rbuf[i] !== m.wbuf[i]) $fatal(1, "FAIL  qspi_mem：256 拍的 burst，第 %0d 个字得到 %h，应当是 %h", i, m.rbuf[i], m.wbuf[i]);
        end
        m.stall = 0;

        // ── ⑤ 原样交换 ──
        flash_read(24'h001000, 1);                    // flash 正开着，也要能插进来
        spi(8'h9f, 1'b0); spi(8'hff, 1'b0); id[0] = got; spi(8'hff, 1'b0); id[1] = got; spi(8'hff, 1'b1); id[2] = got;
        if ({id[0], id[1], id[2]} !== 24'hef4018) $fatal(1, "FAIL  qspi_mem：flash 的 ID 读到 %h %h %h", id[0], id[1], id[2]);
        spi(8'h06, 1'b1); spi(8'h20, 1'b0); spi(8'h01, 1'b0); spi(8'h00, 1'b0); spi(8'h00, 1'b1); wait_ready();
        flash_read(24'h010000, 16);
        if (m.rbuf[7] !== 32'hffff_ffff) $fatal(1, "FAIL  qspi_mem：擦过的地方应当全是 1");
        spi(8'h06, 1'b1); spi(8'h02, 1'b0); spi(8'h01, 1'b0); spi(8'h00, 1'b0); spi(8'h10, 1'b0);
        for (int i = 0; i < 16; i++) spi(8'(i * 17), i == 15);
        wait_ready();
        flash_read(24'h010010, 4);
        if (m.rbuf[1] !== 32'h77665544) $fatal(1, "FAIL  qspi_mem：写进 flash 的，读回来是 %h", m.rbuf[1]);

        // ── ⑥ 复位键：不管正做到哪一步，松开以后一切照旧 ──
        for (int k = 0; k < 12; k++) begin
            fork
                m.read((k[0] ? PSRAM : FLASH) + 32'h200, 16);
                begin
                    repeat (5 + 7 * k) @(posedge clk);
                    @(negedge clk) rst = 1'b1;
                end
            join_any
            disable fork;
            m.a_valid = 1'b0; m.w_valid = 1'b0; m.r_ready = 1'b0;
            repeat (20) @(negedge clk);
            u2.asleep = 1'b1;                         // 复位键也会让 FPGA 重新装一遍位流
            rst = 1'b0;
            flash_read(24'h000200, 2);
            m.fill(4, 1'b0); m.write(PSRAM + 32'h40, 4); m.read(PSRAM + 32'h40, 4);
            if (m.rbuf[3] !== m.wbuf[3]) $fatal(1, "FAIL  qspi_mem：复位之后 PSRAM 不对了");
        end

        $display("PASS  qspi_mem：%0d MHz，%0d 次访问；flash 收到 %0d 条命令，PSRAM %0d 条，它的片选最长低了 %0.2f 微秒",
                 mhz, m.count, u2.commands, u3.commands, u3.longest / 1000.0);
        $finish;
    end
    initial begin
        #2_000_000_000;
        $fatal(1, "FAIL  qspi_mem：等太久了");
    end
endmodule
