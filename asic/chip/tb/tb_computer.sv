// 小电脑的测试台：布完线的网表，六万多个单元，从 48 个引脚外面看它开机。
// 板子上的器件用 computer/sim/parts 里的模型：flash、PSRAM、串口桥，它们比真的芯片还挑剔，时序不对就报错停下。
// 查六件事：复位时放开 flash 的每一根线；松开复位以后 DONE 放手；JTAG 认得出芯片，能叫处理器停下、说出停在哪里、再放它走；
// 启动程序从串口打招呼；行同步 32 µs 一次；屏幕上真的有画面。
//   +long   等招呼的整句话说完（多仿真 7 毫秒）
`timescale 1ns/1ps
module tb;
    logic clk = 1'b0, run = 1'b0, rst_n = 1'b0, vcc = 1'b0;     // 板子上的复位芯片从一开始就按着复位
    always begin #20.0; clk = run && !clk; end

    wire       clk_w = clk, rst_w = rst_n, done, tx, rx, tck, tms, tdi, tdo, sck, fcs_n, pcs_n, hs, vs;
    wire [3:0] q;
    wire [5:0] rgb;
    wire       off = 1'b1;                      // 没有按下的键、没有插的卡和键盘：上拉电阻把线拉在 1
    pullup (done);  pullup (sck);  pullup (fcs_n);  pullup (pcs_n);  pullup (q[2]);  pullup (q[3]);

    chip_top dut (
        .CLK25(clk_w), .RST_N(rst_w), .DONE(done), .UART_RX(rx), .UART_TX(tx),
        .QSPI_IO0(q[0]), .QSPI_IO1(q[1]), .QSPI_IO2(q[2]), .QSPI_IO3(q[3]), .QSPI_SCK(sck), .FLASH_CS_N(fcs_n), .PSRAM_CS_N(pcs_n),
        .EXT0(tck), .EXT1(tms), .EXT2(tdi), .EXT3(tdo), .EXT4(), .EXT5(),
        .BTN_UP_N(off), .BTN_DOWN_N(off), .BTN_LEFT_N(off), .BTN_RIGHT_N(off), .BTN_A_N(off), .PS2_CLK(off), .PS2_DAT(off),
        .SD_MISO(off), .SD_CS_N(), .SD_SCK(), .SD_MOSI(), .AUDIO(), .LED_R_N(), .LED_G_N(), .LED_B_N(),
        .VGA_HS(hs), .VGA_VS(vs), .VGA_R1(rgb[5]), .VGA_R0(rgb[4]), .VGA_G1(rgb[3]), .VGA_G0(rgb[2]), .VGA_B1(rgb[1]), .VGA_B0(rgb[0])
    );
    wire fcs_p = vcc ? fcs_n : 1'b1, pcs_p = vcc ? pcs_n : 1'b1, sck_p = vcc ? sck : 1'b0;      // 3.3 V 没有来的时候，这两颗器件什么也不理
    flash_w25q128  #(.WORDS(1024)) u2 (.p1_cs_n(fcs_p), .p2_do_io1(q[1]), .p3_wp_n_io2(q[2]), .p4_gnd(1'b0), .p5_di_io0(q[0]), .p6_clk(sck_p), .p7_hold_n_io3(q[3]), .p8_vcc(vcc));
    psram_aps6404l #(.WORDS(4096)) u3 (.p1_ce_n(pcs_p), .p2_so_sio1(q[1]), .p3_sio2(q[2]), .p4_vss(1'b0), .p5_si_sio0(q[0]), .p6_clk(sck_p), .p7_sio3(q[3]), .p8_vdd(vcc));
    usb_uart       #(.SHOW(1'b0))  u4 (.txd(rx), .rxd(tx));
    jtag_host                      j  (.tck, .tms, .tdi, .tdo);

    task automatic want(input string what, input logic [31:0] is, input logic [31:0] ought);
        if (is !== ought) begin
            $display("FAIL  computer：%0.1f µs，%s 是 %h，应当是 %h", $realtime / 1000.0, what, is, ought);
            $finish;
        end
    endtask

    // ── 屏幕 ──
    int      lines = 0;
    realtime last = 0, gap = 0;
    logic    lit = 1'b0;                        // 见过不是黑的点
    always @(negedge hs) begin
        gap  = $realtime - last;
        last = $realtime;
        lines++;
    end
    always @(posedge clk) if (rgb !== 6'd0 && ^rgb !== 1'bx) lit = 1'b1;

    // ── 经过 JTAG 读写调试模块。读要两趟：第二趟才拿到第一趟的结果 ──
    localparam logic [6:0] DATA0 = 7'h04, DMCONTROL = 7'h10, DMSTATUS = 7'h11, COMMAND = 7'h17;
    logic [31:0] got;
    task automatic wr(input logic [6:0] a, input logic [31:0] d);
        begin
            j.dmi(2'd2, a, d);
            j.idle(8);
        end
    endtask
    task automatic rd(input logic [6:0] a);
        begin
            j.dmi(2'd1, a, 32'd0);
            j.idle(8);
            j.dmi(2'd0, 7'd0, 32'd0);
            got = j.data;
        end
    endtask

    task automatic wait_for(input string what, input int b);     // 处理器手上的事做完才理会，多问几次
        begin
            got = 32'd0;
            for (int i = 0; i < 50 && !got[b]; i++) rd(DMSTATUS);
            want(what, {31'd0, got[b]}, 32'd1);
        end
    endtask

    logic [31:0] pc;
    initial begin
        #1000 vcc = 1'b1;                       // 时钟还没有起来：放开那几根线不能等时钟
        #1000 want("复位时的 DONE", {31'd0, done}, 32'd0);
        want("复位时 flash 的线（没有人推，只有上拉）", {25'd0, sck, fcs_n, pcs_n, q}, {25'd0, 5'b11111, 2'bzz});
        run = 1'b1;
        #2000 @(negedge clk) rst_n = 1'b1;
        wait (done === 1'b1);
        $display("  %8.1f µs  DONE 放手，芯片开始工作", $realtime / 1000.0);
        #(20_000.0);
        j.lo = 90000;                           // 5 MHz，和芯片的时钟没有关系
        j.hi = 110000;
        j.reset();
        j.scan(1'b0, 32, 64'd0);
        want("JTAG 的 IDCODE", j.got[31:0], 32'h1003_2001);
        j.ir(5'h11);
        wr(DMCONTROL, 32'h0000_0001);
        wr(DMCONTROL, 32'h8000_0001);           // 停下
        wait_for("处理器停下了", 9);
        wr(COMMAND, 32'h0022_07b1);             // 停在哪里：CSR dpc
        rd(DATA0);
        pc = got;
        if (!(pc >= 32'h0000_1000 && pc < 32'h0000_2000)) want("处理器停在哪里（应当在启动 ROM 里）", pc, 32'h0000_1000);
        wr(DMCONTROL, 32'h4000_0001);           // 接着走
        wait_for("处理器接着跑了", 17);
        $display("  %8.1f µs  JTAG：IDCODE 10032001，处理器停在 %h，又放它走了", $realtime / 1000.0, pc);
        if ($test$plusargs("long")) u4.expect_text("G1C  RV32IMAC 25 MHz, 8 MB", 10.0e6);
        else                        u4.expect_text("G1C", 2.0e6);
        $display("  %8.1f µs  串口收到了招呼", $realtime / 1000.0);
        want("行同步的间隔（ns）", $rtoi(gap + 0.5), 32'd32000);
        want("屏幕上有画面", {31'd0, lit}, 32'd1);
        $display("PASS  computer：网表从引脚外面看，开机正常；扫了 %0d 行画面，仿真了 %0.0f µs", lines, $realtime / 1000.0);
        $finish;
    end
    initial begin
        #(15_000_000.0);
        $display("FAIL  computer：15 毫秒了还没有完");
        $finish;
    end
endmodule
