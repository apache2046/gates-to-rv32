// 变体 C（自己的芯片），从焊盘里面那一圈信号看。整台机器的仿真（sim/）照不到的几件事：
//   一 按着复位：flash 的每一根线都要放开，DONE 是低的。时钟停着也一样：烧写器要用这组线，而那时晶振可能还没有起振
//   二 JTAG：EXT0 – EXT3 开机就是 TCK、TMS、TDI、TDO。问芯片是谁，叫处理器停下，看它停在哪里，读写内存，再放它走
//   三 软件说不要 JTAG 了（GPIO 的第 31 位），那四根脚就还给扩展口
//   四 正在给 flash 送命令的时候按下复位：不等下一个时钟沿，线马上放开
// 只碰引脚，所以综合出来的网表也能拿来试：make sim-g1_chip GATES="网表.v 单元库.v"（顶层还叫 g1_chip，没有参数）
`timescale 1ns/1ps
module tb_g1_chip;
    logic clk = 1'b0, run = 1'b0, rst_n = 1'b1;
    always begin #20.0; clk = run && !clk; end

    // ── 引脚 ── 有 oe 的，板子上才有值；没有人推的线被上拉电阻拉高（IO0、IO1 没有上拉）
    logic       done_oe, sck_o, sck_oe, fcs_o, fcs_oe, pcs_o, pcs_oe, uart_tx, tck, tms, tdi, tdo;
    logic [3:0] q_o, q_oe;
    logic [5:0] e_o, e_oe, e_i;
    wire        sck, fcs_n, pcs_n;
    wire  [3:0] q;
    logic       vcc = 1'b0;
    assign (strong0, strong1) sck   = sck_oe ? sck_o : 1'bz;
    assign (strong0, strong1) fcs_n = fcs_oe ? fcs_o : 1'bz;
    assign (strong0, strong1) pcs_n = pcs_oe ? pcs_o : 1'bz;
    for (genvar i = 0; i < 4; i++) begin : g_q
        assign q[i] = q_oe[i] ? q_o[i] : 1'bz;
    end
    pullup (sck);
    pullup (fcs_n);
    pullup (pcs_n);
    pullup (q[2]);
    pullup (q[3]);
    assign tdo = e_oe[3] ? e_o[3] : 1'bz;
    assign e_i = {2'b00, tdo, tdi, tms, tck};

`ifdef NETLIST
    g1_chip dut (
`else
    g1_chip #(.CHIP(1'b1), .ROM_INIT("rtl/boot.hex"), .FONT("rtl/font.hex"), .KEYS("rtl/keys.hex")) dut (
`endif
        .clk25_i(clk), .rst_n_i(rst_n), .done_oe,
        .btn_up_n_i(1'b1), .btn_down_n_i(1'b1), .btn_left_n_i(1'b1), .btn_right_n_i(1'b1), .btn_a_n_i(1'b1),
        .uart_rx_i(1'b1), .uart_tx_o(uart_tx), .qspi_sck_o(sck_o), .qspi_sck_oe(sck_oe),
        .flash_cs_n_o(fcs_o), .flash_cs_n_oe(fcs_oe), .psram_cs_n_o(pcs_o), .psram_cs_n_oe(pcs_oe),
        .qspi_io0_i(q[0]), .qspi_io0_o(q_o[0]), .qspi_io0_oe(q_oe[0]),
        .qspi_io1_i(q[1]), .qspi_io1_o(q_o[1]), .qspi_io1_oe(q_oe[1]),
        .qspi_io2_i(q[2]), .qspi_io2_o(q_o[2]), .qspi_io2_oe(q_oe[2]),
        .qspi_io3_i(q[3]), .qspi_io3_o(q_o[3]), .qspi_io3_oe(q_oe[3]),
        .sd_cs_n_o(), .sd_sck_o(), .sd_mosi_o(), .sd_miso_i(1'b1),
        .ps2_clk_i(1'b1), .ps2_clk_oe(), .ps2_dat_i(1'b1), .ps2_dat_oe(), .audio_o(),
        .ext0_i(e_i[0]), .ext0_o(e_o[0]), .ext0_oe(e_oe[0]), .ext1_i(e_i[1]), .ext1_o(e_o[1]), .ext1_oe(e_oe[1]),
        .ext2_i(e_i[2]), .ext2_o(e_o[2]), .ext2_oe(e_oe[2]), .ext3_i(e_i[3]), .ext3_o(e_o[3]), .ext3_oe(e_oe[3]),
        .ext4_i(e_i[4]), .ext4_o(e_o[4]), .ext4_oe(e_oe[4]), .ext5_i(e_i[5]), .ext5_o(e_o[5]), .ext5_oe(e_oe[5]),
        .led_r_n_oe(), .led_g_n_oe(), .led_b_n_oe(), .vga_hs_o(), .vga_vs_o(),
        .vga_r0_o(), .vga_r1_o(), .vga_g0_o(), .vga_g1_o(), .vga_b0_o(), .vga_b1_o()
    );
    flash_w25q128 #(.WORDS(1024)) u2 (
        .p1_cs_n(fcs_n), .p2_do_io1(q[1]), .p3_wp_n_io2(q[2]), .p4_gnd(1'b0),
        .p5_di_io0(q[0]), .p6_clk(sck), .p7_hold_n_io3(q[3]), .p8_vcc(vcc)
    );
    psram_aps6404l u3 (
        .p1_ce_n(pcs_n), .p2_so_sio1(q[1]), .p3_sio2(q[2]), .p4_vss(1'b0),
        .p5_si_sio0(q[0]), .p6_clk(sck), .p7_sio3(q[3]), .p8_vdd(vcc)
    );
    usb_uart #(.SHOW(1'b0)) u4 (.txd(), .rxd(uart_tx));
    jtag_host j (.tck, .tms, .tdi, .tdo);

    task automatic check(input string what, input logic [31:0] is, input logic [31:0] ought);
        if (is !== ought) $fatal(1, "FAIL  tb_g1_chip：%0.1f 微秒，%s 是 %h，应当是 %h", $realtime / 1000.0, what, is, ought);
    endtask
    task automatic all_released(input string when_);
        if ({sck_oe, fcs_oe, pcs_oe, q_oe} !== 7'd0)
            $fatal(1, "FAIL  tb_g1_chip：%s，flash 的线没有全部放开：SCK %b CS %b%b IO %b", when_, sck_oe, fcs_oe, pcs_oe, q_oe);
        if (done_oe !== 1'b1)
            $fatal(1, "FAIL  tb_g1_chip：%s，DONE 应当是低的", when_);
        if (uart_tx !== 1'b1)
            $fatal(1, "FAIL  tb_g1_chip：%s，串口线应当是高的，不然电脑那头会收到乱码", when_);
    endtask

    // ── 经过 JTAG 读写调试模块的寄存器。读要两趟：第二趟才拿到第一趟的结果 ──
    localparam logic [6:0] DATA0 = 7'h04, DMCONTROL = 7'h10, DMSTATUS = 7'h11, ABSTRACTCS = 7'h16, COMMAND = 7'h17,
                           SBCS = 7'h38, SBADDRESS0 = 7'h39, SBDATA0 = 7'h3c;
    task automatic wr(input logic [6:0] a, input logic [31:0] d);
        j.dmi(2'd2, a, d);
        j.idle(8);
    endtask
    logic [31:0] got;
    task automatic rd(input logic [6:0] a);
        begin
            j.dmi(2'd1, a, 32'd0);
            j.idle(8);
            j.dmi(2'd0, 7'd0, 32'd0);
            if (j.stat != 2'd0) $fatal(1, "FAIL  tb_g1_chip：DMI 说 %0d", j.stat);
            got = j.data;
        end
    endtask
    task automatic until_(input string what, input int b);
        for (int i = 0; i <= 50; i++) begin
            rd(DMSTATUS);
            if (got[b]) i = 100;
            else if (i == 50) $fatal(1, "FAIL  tb_g1_chip：等不到 %s，dmstatus = %h", what, got);
        end
    endtask

    logic [31:0] pc, rom [0:1023];
    initial begin
        $readmemh("rtl/boot.hex", rom);
        if ($test$plusargs("wave")) begin
            $dumpfile("build/tb_g1_chip.vcd");
            $dumpvars(0, tb_g1_chip);
        end
        // 一 电源好了，时钟还没有来：触发器里全是随机数（make 用三个种子各跑一遍），能靠的只有异步复位。
        //    真的触发器看的是复位的电平；仿真器只看沿，所以一开始要让它落一次
        #1 rst_n = 1'b0;
        #1000 vcc = 1'b1;
        #1000 all_released("时钟还没有来，按着复位");
        run = 1'b1;
        #1000 all_released("按着复位");
        u2.asleep = 1'b1;
        @(negedge clk) rst_n = 1'b1;
        wait (done_oe === 1'b0);
        if ($realtime < 2000.0) $fatal(1, "FAIL  DONE 来得太早");

        // 二 JTAG。5 MHz，和芯片的时钟没有关系
        j.lo = 90000;
        j.hi = 110000;
        #(50_000.0);
        j.reset();
        j.scan(1'b0, 32, 64'd0);
        check("IDCODE", j.got[31:0], 32'h1003_2001);
        j.ir(5'h11);
        wr(DMCONTROL, 32'h0000_0001);
        wr(DMCONTROL, 32'h1000_0001);
        until_("处理器在跑", 11);
        wr(DMCONTROL, 32'h8000_0001);
        until_("处理器停下", 9);
        wr(COMMAND, 32'h0022_07b1);                          // 停在哪里：CSR dpc
        rd(ABSTRACTCS);
        check("抽象命令的结果", {29'd0, got[10:8]}, 32'd0);
        rd(DATA0);
        pc = got;
        if (pc < 32'h0000_1000 || pc >= 32'h0000_2000) $fatal(1, "FAIL  tb_g1_chip：处理器停在 %h，这时候应当在启动 ROM 里", pc);
        wr(SBCS, 32'h0014_0000);                             // 系统总线：32 位一次，写了地址就读
        wr(SBADDRESS0, 32'h0000_1000);
        rd(SBDATA0);
        check("启动 ROM 的第一个字", got, rom[0]);
        wr(SBCS, 32'h0004_0000);
        wr(SBADDRESS0, 32'h4000_0040);                       // 片上 RAM
        wr(SBDATA0, 32'hcafe_0001);
        wr(SBADDRESS0, 32'h8012_3454);                       // PSRAM
        wr(SBDATA0, 32'hcafe_0002);
        j.idle(20);
        check("从 JTAG 写进 PSRAM 的字", u3.mem[23'h12_3454 >> 2], 32'hcafe_0002);
        wr(SBCS, 32'h0014_0000);
        wr(SBADDRESS0, 32'h4000_0040);
        rd(SBDATA0);
        check("从 JTAG 写进片上 RAM 的字", got, 32'hcafe_0001);
        wr(SBADDRESS0, 32'h3012_3454);                       // 同一个字，换一个窗口看
        j.idle(20);
        rd(SBDATA0);
        check("PSRAM 的另一个窗口", got, 32'hcafe_0002);

        // 三 替软件写 GPIO：不要 JTAG 了，EXT3 送 1
        if (e_oe !== 6'b001000) $fatal(1, "FAIL  tb_g1_chip：有 JTAG 的时候，扩展口应当只有 TDO 在往外送，现在是 %b", e_oe);
        wr(DMCONTROL, 32'h4000_0001);                        // 先放处理器走
        until_("处理器接着跑", 17);
        wr(SBCS, 32'h0004_0000);
        wr(SBADDRESS0, 32'h1001_0000);
        wr(SBDATA0, 32'h802a_1500);
        #(5_000.0);
        if (e_oe !== 6'b101010 || (e_o & e_oe) !== 6'b000000)
            $fatal(1, "FAIL  tb_g1_chip：扩展口应当是 101010 在推、都推 0，现在是 %b、%b", e_oe, e_o);

        // 四 处理器接着跑。flash 是空的，启动 ROM 会来读它；命令送到一半，四根数据线都在推，按下复位
        wait (fcs_n === 1'b0 && q_oe === 4'hf);
        @(posedge clk);
        #7.0 rst_n = 1'b0;
        #1.0 all_released("刚按下复位，时钟沿还没有到");
        #(2_000.0) all_released("按着复位");
        u2.asleep = 1'b1;
        rst_n = 1'b1;
        u4.expect_text("G1C", 40.0e6);
        $display("PASS  tb_g1_chip：复位时放开全部 flash 的线；JTAG 认得出芯片，处理器停在 %h，两种内存都能读写；扩展口能要回来", pc);
        $finish;
    end
    initial begin
        #(100_000_000.0);
        $fatal(1, "FAIL  tb_g1_chip：超时");
    end
endmodule
