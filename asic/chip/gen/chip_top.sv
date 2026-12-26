// 芯片的顶层：一圈 IO 单元，中间是真正的电路。由 ring.py 照 computer/pins.csv 生成，不要手改。
// 每个 IO 单元都有四根电源：iovdd / iovss 是 3.3 V 那一边，vdd / vss 是 1.2 V 的内核。相邻的单元靠在一起，环就接通了。
`default_nettype none

`ifdef USE_POWER_PINS
    `define PG .iovdd(IOVDD), .iovss(IOVSS), .vdd(VDD), .vss(VSS)
    `define PGC `PG,
`else
    `define PG
    `define PGC
`endif
`ifndef CORE
    `define CORE chip_core
`endif

module chip_top (
`ifdef USE_POWER_PINS
    inout wire IOVDD, inout wire IOVSS, inout wire VDD, inout wire VSS,
`endif
    inout wire BTN_UP_N,      //  2  按键：上（按下是 0）
    inout wire BTN_DOWN_N,    //  3  按键：下
    inout wire BTN_LEFT_N,    //  4  按键：左
    inout wire UART_RX,       //  6  串口：从 USB 桥收
    inout wire DONE,          //  7  准备好了：FPGA 装好位流、芯片启动完毕时松开，灯亮（板上 2.2 kΩ 上拉）
    inout wire RST_N,         //  8  复位（低有效）：板上的复位芯片等电源都稳了才放开
    inout wire UART_TX,       //  9  串口：发给 USB 桥
    inout wire BTN_RIGHT_N,   // 10  按键：右
    inout wire BTN_A_N,       // 11  按键：A
    inout wire QSPI_IO2,      // 12  flash 和 PSRAM 共用的数据线 2
    inout wire QSPI_IO3,      // 13  flash 和 PSRAM 共用的数据线 3
    inout wire QSPI_IO0,      // 14  flash 和 PSRAM 共用的数据线 0（单线模式：芯片发）
    inout wire QSPI_SCK,      // 15  flash 和 PSRAM 共用的时钟
    inout wire FLASH_CS_N,    // 16  flash 片选
    inout wire QSPI_IO1,      // 17  flash 和 PSRAM 共用的数据线 1（单线模式：芯片收）
    inout wire PSRAM_CS_N,    // 18  PSRAM 片选
    inout wire SD_CS_N,       // 19  存储卡片选
    inout wire SD_SCK,        // 20  存储卡时钟
    inout wire SD_MOSI,       // 21  存储卡：芯片发
    inout wire SD_MISO,       // 23  存储卡：芯片收
    inout wire PS2_CLK,       // 25  键盘时钟（开漏；键盘是 5 V 的，板上有电平转换）
    inout wire PS2_DAT,       // 26  键盘数据（开漏；键盘是 5 V 的，板上有电平转换）
    inout wire AUDIO,         // 27  声音：PWM，板上滤波
    inout wire EXT0,          // 28  扩展口；JTAG 的 TCK
    inout wire EXT1,          // 31  扩展口；JTAG 的 TMS
    inout wire EXT2,          // 32  扩展口；JTAG 的 TDI
    inout wire EXT3,          // 34  扩展口；JTAG 的 TDO
    inout wire CLK25,         // 35  25 MHz 晶振
    inout wire EXT4,          // 36  扩展口
    inout wire EXT5,          // 37  扩展口
    inout wire VGA_VS,        // 38  场同步
    inout wire LED_R_N,       // 39  三色灯的红（拉低亮）
    inout wire LED_G_N,       // 40  三色灯的绿
    inout wire LED_B_N,       // 41  三色灯的蓝
    inout wire VGA_HS,        // 42  行同步
    inout wire VGA_B0,        // 43  蓝，低位
    inout wire VGA_B1,        // 44  蓝，高位
    inout wire VGA_G0,        // 45  绿，低位
    inout wire VGA_G1,        // 46  绿，高位
    inout wire VGA_R0,        // 47  红，低位
    inout wire VGA_R1         // 48  红，高位
);
    logic btn_up_n_i, btn_down_n_i, btn_left_n_i, uart_rx_i, done_oe, rst_n_i, uart_tx_o, btn_right_n_i;
    logic btn_a_n_i, qspi_io2_i, qspi_io2_o, qspi_io2_oe, qspi_io3_i, qspi_io3_o, qspi_io3_oe, qspi_io0_i;
    logic qspi_io0_o, qspi_io0_oe, qspi_sck_o, qspi_sck_oe, flash_cs_n_o, flash_cs_n_oe, qspi_io1_i, qspi_io1_o;
    logic qspi_io1_oe, psram_cs_n_o, psram_cs_n_oe, sd_cs_n_o, sd_sck_o, sd_mosi_o, sd_miso_i, ps2_clk_i;
    logic ps2_clk_oe, ps2_dat_i, ps2_dat_oe, audio_o, ext0_i, ext0_o, ext0_oe, ext1_i;
    logic ext1_o, ext1_oe, ext2_i, ext2_o, ext2_oe, ext3_i, ext3_o, ext3_oe;
    logic clk25_i, ext4_i, ext4_o, ext4_oe, ext5_i, ext5_o, ext5_oe, vga_vs_o;
    logic led_r_n_oe, led_g_n_oe, led_b_n_oe, vga_hs_o, vga_b0_o, vga_b1_o, vga_g0_o, vga_g1_o;
    logic vga_r0_o, vga_r1_o;

    // 左边，从上往下
    (* keep *) sg13g2_IOPadIOVdd        p01_iovdd (`PG);
    (* keep *) sg13g2_IOPadIOVss        g01_iovss (`PG);
    sg13g2_IOPadIn           p02_btn_up_n (`PGC .pad(BTN_UP_N), .p2c(btn_up_n_i));
    sg13g2_IOPadIn           p03_btn_down_n (`PGC .pad(BTN_DOWN_N), .p2c(btn_down_n_i));
    sg13g2_IOPadIn           p04_btn_left_n (`PGC .pad(BTN_LEFT_N), .p2c(btn_left_n_i));
    (* keep *) sg13g2_IOPadVdd          p05_vdd (`PG);
    (* keep *) sg13g2_IOPadVss          g05_vss (`PG);
    sg13g2_IOPadIn           p06_uart_rx (`PGC .pad(UART_RX), .p2c(uart_rx_i));
    sg13g2_IOPadTriOut16mA   p07_done (`PGC .pad(DONE), .c2p_en(done_oe), .c2p(1'b0));
    sg13g2_IOPadIn           p08_rst_n (`PGC .pad(RST_N), .p2c(rst_n_i));
    sg13g2_IOPadOut16mA      p09_uart_tx (`PGC .pad(UART_TX), .c2p(uart_tx_o));
    sg13g2_IOPadIn           p10_btn_right_n (`PGC .pad(BTN_RIGHT_N), .p2c(btn_right_n_i));
    sg13g2_IOPadIn           p11_btn_a_n (`PGC .pad(BTN_A_N), .p2c(btn_a_n_i));
    sg13g2_IOPadInOut30mA    p12_qspi_io2 (`PGC .pad(QSPI_IO2), .p2c(qspi_io2_i), .c2p(qspi_io2_o), .c2p_en(qspi_io2_oe));

    // 下边，从左往右
    sg13g2_IOPadInOut30mA    p13_qspi_io3 (`PGC .pad(QSPI_IO3), .p2c(qspi_io3_i), .c2p(qspi_io3_o), .c2p_en(qspi_io3_oe));
    sg13g2_IOPadInOut30mA    p14_qspi_io0 (`PGC .pad(QSPI_IO0), .p2c(qspi_io0_i), .c2p(qspi_io0_o), .c2p_en(qspi_io0_oe));
    sg13g2_IOPadTriOut30mA   p15_qspi_sck (`PGC .pad(QSPI_SCK), .c2p(qspi_sck_o), .c2p_en(qspi_sck_oe));
    sg13g2_IOPadTriOut30mA   p16_flash_cs_n (`PGC .pad(FLASH_CS_N), .c2p(flash_cs_n_o), .c2p_en(flash_cs_n_oe));
    (* keep *) sg13g2_IOPadIOVss        g16_iovss (`PG);
    sg13g2_IOPadInOut30mA    p17_qspi_io1 (`PGC .pad(QSPI_IO1), .p2c(qspi_io1_i), .c2p(qspi_io1_o), .c2p_en(qspi_io1_oe));
    sg13g2_IOPadTriOut30mA   p18_psram_cs_n (`PGC .pad(PSRAM_CS_N), .c2p(psram_cs_n_o), .c2p_en(psram_cs_n_oe));
    sg13g2_IOPadOut30mA      p19_sd_cs_n (`PGC .pad(SD_CS_N), .c2p(sd_cs_n_o));
    sg13g2_IOPadOut30mA      p20_sd_sck (`PGC .pad(SD_SCK), .c2p(sd_sck_o));
    sg13g2_IOPadOut30mA      p21_sd_mosi (`PGC .pad(SD_MOSI), .c2p(sd_mosi_o));
    (* keep *) sg13g2_IOPadIOVdd        p22_iovdd (`PG);
    (* keep *) sg13g2_IOPadIOVss        g22_iovss (`PG);
    sg13g2_IOPadIn           p23_sd_miso (`PGC .pad(SD_MISO), .p2c(sd_miso_i));
    (* keep *) sg13g2_IOPadVss          g24_vss (`PG);

    // 右边，从下往上
    sg13g2_IOPadInOut16mA    p25_ps2_clk (`PGC .pad(PS2_CLK), .p2c(ps2_clk_i), .c2p_en(ps2_clk_oe), .c2p(1'b0));
    sg13g2_IOPadInOut16mA    p26_ps2_dat (`PGC .pad(PS2_DAT), .p2c(ps2_dat_i), .c2p_en(ps2_dat_oe), .c2p(1'b0));
    sg13g2_IOPadOut16mA      p27_audio (`PGC .pad(AUDIO), .c2p(audio_o));
    sg13g2_IOPadInOut16mA    p28_ext0 (`PGC .pad(EXT0), .p2c(ext0_i), .c2p(ext0_o), .c2p_en(ext0_oe));
    (* keep *) sg13g2_IOPadVdd          p29_vdd (`PG);
    (* keep *) sg13g2_IOPadVdd          p30_vdd (`PG);
    (* keep *) sg13g2_IOPadVss          g30_vss (`PG);
    sg13g2_IOPadInOut16mA    p31_ext1 (`PGC .pad(EXT1), .p2c(ext1_i), .c2p(ext1_o), .c2p_en(ext1_oe));
    sg13g2_IOPadInOut16mA    p32_ext2 (`PGC .pad(EXT2), .p2c(ext2_i), .c2p(ext2_o), .c2p_en(ext2_oe));
    (* keep *) sg13g2_IOPadIOVdd        p33_iovdd (`PG);
    (* keep *) sg13g2_IOPadIOVss        g33_iovss (`PG);
    sg13g2_IOPadInOut16mA    p34_ext3 (`PGC .pad(EXT3), .p2c(ext3_i), .c2p(ext3_o), .c2p_en(ext3_oe));
    sg13g2_IOPadIn           p35_clk25 (`PGC .pad(CLK25), .p2c(clk25_i));
    sg13g2_IOPadInOut16mA    p36_ext4 (`PGC .pad(EXT4), .p2c(ext4_i), .c2p(ext4_o), .c2p_en(ext4_oe));

    // 上边，从右往左
    sg13g2_IOPadInOut16mA    p37_ext5 (`PGC .pad(EXT5), .p2c(ext5_i), .c2p(ext5_o), .c2p_en(ext5_oe));
    sg13g2_IOPadOut30mA      p38_vga_vs (`PGC .pad(VGA_VS), .c2p(vga_vs_o));
    sg13g2_IOPadTriOut30mA   p39_led_r_n (`PGC .pad(LED_R_N), .c2p_en(led_r_n_oe), .c2p(1'b0));
    sg13g2_IOPadTriOut30mA   p40_led_g_n (`PGC .pad(LED_G_N), .c2p_en(led_g_n_oe), .c2p(1'b0));
    (* keep *) sg13g2_IOPadIOVss        g40_iovss (`PG);
    sg13g2_IOPadTriOut30mA   p41_led_b_n (`PGC .pad(LED_B_N), .c2p_en(led_b_n_oe), .c2p(1'b0));
    sg13g2_IOPadOut30mA      p42_vga_hs (`PGC .pad(VGA_HS), .c2p(vga_hs_o));
    sg13g2_IOPadOut30mA      p43_vga_b0 (`PGC .pad(VGA_B0), .c2p(vga_b0_o));
    sg13g2_IOPadOut30mA      p44_vga_b1 (`PGC .pad(VGA_B1), .c2p(vga_b1_o));
    sg13g2_IOPadOut30mA      p45_vga_g0 (`PGC .pad(VGA_G0), .c2p(vga_g0_o));
    (* keep *) sg13g2_IOPadVss          g45_vss (`PG);
    sg13g2_IOPadOut30mA      p46_vga_g1 (`PGC .pad(VGA_G1), .c2p(vga_g1_o));
    sg13g2_IOPadOut30mA      p47_vga_r0 (`PGC .pad(VGA_R0), .c2p(vga_r0_o));
    sg13g2_IOPadOut30mA      p48_vga_r1 (`PGC .pad(VGA_R1), .c2p(vga_r1_o));

    (* keep *) `CORE u_core (
        .btn_up_n_i, .btn_down_n_i, .btn_left_n_i, .uart_rx_i, .done_oe, .rst_n_i,
        .uart_tx_o, .btn_right_n_i, .btn_a_n_i, .qspi_io2_i, .qspi_io2_o, .qspi_io2_oe,
        .qspi_io3_i, .qspi_io3_o, .qspi_io3_oe, .qspi_io0_i, .qspi_io0_o, .qspi_io0_oe,
        .qspi_sck_o, .qspi_sck_oe, .flash_cs_n_o, .flash_cs_n_oe, .qspi_io1_i, .qspi_io1_o,
        .qspi_io1_oe, .psram_cs_n_o, .psram_cs_n_oe, .sd_cs_n_o, .sd_sck_o, .sd_mosi_o,
        .sd_miso_i, .ps2_clk_i, .ps2_clk_oe, .ps2_dat_i, .ps2_dat_oe, .audio_o,
        .ext0_i, .ext0_o, .ext0_oe, .ext1_i, .ext1_o, .ext1_oe,
        .ext2_i, .ext2_o, .ext2_oe, .ext3_i, .ext3_o, .ext3_oe,
        .clk25_i, .ext4_i, .ext4_o, .ext4_oe, .ext5_i, .ext5_o,
        .ext5_oe, .vga_vs_o, .led_r_n_oe, .led_g_n_oe, .led_b_n_oe, .vga_hs_o,
        .vga_b0_o, .vga_b1_o, .vga_g0_o, .vga_g1_o, .vga_r0_o, .vga_r1_o
    );
endmodule

`undef PG
`undef PGC
`default_nettype wire
