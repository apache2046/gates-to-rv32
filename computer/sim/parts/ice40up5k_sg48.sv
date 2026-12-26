// U1：iCE40UP5K-SG48，里面装着小电脑 G1。每只脚一个端口，次序就是引脚的编号，49 是底下的大焊盘。由 fpga/pins.py --package 生成，不要手改。
// 装的是模块 g1_fpga：可以是 rtl/g1_fpga.sv，也可以是从位流读回来的门级网表，名字和端口都一样。
//
// 上电以后它先不是 G1，而是一片空的 FPGA，自己去 flash 里取位流（依据：Lattice FPGA-TN-02001 的 3.4、3.5 两版，和数据手册 FPGA-DS-02008-2.4）：
//   电源：1.2 V 要先来，3.3 V 后来；电源都稳了以后，CRESET_B 至少还要低 200 纳秒。没有人给它这一下，它就不动
//   CRESET_B 低：全部引脚松手，只有很弱的上拉；CDONE 拉低
//   CRESET_B 升高：看一眼 SPI_SS，是高就当主设备。等 1.2 毫秒 → 送 AB 把 flash 叫醒 → 至少 10 微秒以后送 0B，从地址 0 读 104 161 个字节
//   读到的不对（没有 7E AA 99 7E 开头）：CDONE 一直是低，机器不动。这样，接错一根 SPI 线，灯就不亮
//   读完：送 B9，让 flash 睡觉（icepack 不加 -s 就是这样）→ CDONE 松手 → 再走 17 个时钟，普通引脚交给设计 → 走满 49 个，四根 SPI 线也交出去
// 所以设计对 flash 说的第一句话必须是 AB，不然 flash 听不见。+nosleep：位流是用 icepack -s 做的，不送 B9。
// 位流有一百多万位，一位一位送要仿真很久，所以默认只取头 256 个字节；+fullconfig 全部取完，并且逐个和 +bitstream=文件（$readmemh，每行一个字节）比较。
// 每配置一次，所有触发器、所有 RAM 都回到位流里写的初值，等于换了一颗新的芯片。所以这里预备了 ROUNDS 份设计，每次配置用新的一份；
// 没有轮到的和用过的都没有时钟，不费仿真的时间。
`timescale 1ns/1ps
module ice40up5k_sg48 #(
    parameter realtime CLEAR  = 1_200_000.0,         // 清空配置存储器要多久
    parameter realtime BIT    = 83.0,                // 配置时钟大约 12 MHz
    parameter int      ROUNDS = 3
) (
    input wire p1_vccio_2,            // +3V3        引脚用的电源
    inout wire p2_iob_6a,             // BTN_UP_N    按键：上（按下是 0）
    inout wire p3_iob_9b,             // BTN_DOWN_N  按键：下
    inout wire p4_iob_8a,             // BTN_LEFT_N  按键：左
    input wire p5_vcc,                // +1V2        内核电源
    inout wire p6_iob_13b,            // UART_RX     串口：从 USB 桥收
    inout wire p7_cdone,              // DONE        准备好了：FPGA 装好位流、芯片启动完毕时松开，灯亮（板上 2.2 kΩ 上拉）
    inout wire p8_creset_b,           // RST_N       复位（低有效）：板上的复位芯片等电源都稳了才放开
    inout wire p9_iob_16a,            // UART_TX     串口：发给 USB 桥
    inout wire p10_iob_18a,           // BTN_RIGHT_N 按键：右
    inout wire p11_iob_20a,           // BTN_A_N     按键：A
    inout wire p12_iob_22a,           // QSPI_IO2    flash 和 PSRAM 共用的数据线 2
    inout wire p13_iob_24a,           // QSPI_IO3    flash 和 PSRAM 共用的数据线 3
    inout wire p14_iob_32a_spi_so,    // QSPI_IO0    flash 和 PSRAM 共用的数据线 0（单线模式：芯片发）
    inout wire p15_iob_34a_spi_sck,   // QSPI_SCK    flash 和 PSRAM 共用的时钟
    inout wire p16_iob_35b_spi_ss,    // FLASH_CS_N  flash 片选
    inout wire p17_iob_33b_spi_si,    // QSPI_IO1    flash 和 PSRAM 共用的数据线 1（单线模式：芯片收）
    inout wire p18_iob_31b,           // PSRAM_CS_N  PSRAM 片选
    inout wire p19_iob_29b,           // SD_CS_N     存储卡片选
    inout wire p20_iob_25b_g3,        // SD_SCK      存储卡时钟
    inout wire p21_iob_23b,           // SD_MOSI     存储卡：芯片发
    input wire p22_spi_vccio1,        // +3V3        引脚用的电源（flash 那一边）
    inout wire p23_iot_37a,           // SD_MISO     存储卡：芯片收
    input wire p24_vpp_2v5,           // +3V3        只有 FPGA 要（2.3 到 3.46 V，直接接 3.3 V）；芯片版里面是空的
    inout wire p25_iot_36b,           // PS2_CLK     键盘时钟（开漏；键盘是 5 V 的，板上有电平转换）
    inout wire p26_iot_39a,           // PS2_DAT     键盘数据（开漏；键盘是 5 V 的，板上有电平转换）
    inout wire p27_iot_38b,           // AUDIO       声音：PWM，板上滤波
    inout wire p28_iot_41a,           // EXT0        扩展口；JTAG 的 TCK
    input wire p29_vccpll,            // +1V2_PLL    FPGA 的锁相环电源：1.2 V 经过 100 Ω 和电容滤波，给不了大电流；芯片版不能靠它供电
    input wire p30_vcc,               // +1V2        内核电源
    inout wire p31_iot_42b,           // EXT1        扩展口；JTAG 的 TMS
    inout wire p32_iot_43a,           // EXT2        扩展口；JTAG 的 TDI
    input wire p33_vccio_0,           // +3V3        引脚用的电源
    inout wire p34_iot_44b,           // EXT3        扩展口；JTAG 的 TDO
    inout wire p35_iot_46b_g0,        // CLK25       25 MHz 晶振
    inout wire p36_iot_48b,           // EXT4        扩展口
    inout wire p37_iot_45a_g1,        // EXT5        扩展口
    inout wire p38_iot_50b,           // VGA_VS      场同步
    inout wire p39_rgb0,              // LED_R_N     三色灯的红（拉低亮）
    inout wire p40_rgb1,              // LED_G_N     三色灯的绿
    inout wire p41_rgb2,              // LED_B_N     三色灯的蓝
    inout wire p42_iot_51a,           // VGA_HS      行同步
    inout wire p43_iot_49a,           // VGA_B0      蓝，低位
    inout wire p44_iob_3b_g6,         // VGA_B1      蓝，高位
    inout wire p45_iob_5b,            // VGA_G0      绿，低位
    inout wire p46_iob_0a,            // VGA_G1      绿，高位
    inout wire p47_iob_2a,            // VGA_R0      红，低位
    inout wire p48_iob_4a,            // VGA_R1      红，高位
    input wire p49_gnd                // GND         底下的大焊盘
);
    // ── 电源和复位 ── 少一路电源都不工作
    wire power = (p1_vccio_2 === 1'b1 && p5_vcc === 1'b1 && p22_spi_vccio1 === 1'b1 &&
                  p24_vpp_2v5 === 1'b1 && p29_vccpll === 1'b1 && p30_vcc === 1'b1 &&
                  p33_vccio_0 === 1'b1 && p49_gnd === 1'b0);
    logic    seen_low = 1'b0, armed = 1'b0;                           // 电源稳了以后，CRESET_B 低过；低得够久，又升起来了
    realtime t_low = 0;
    wire     reset = !(power && armed);
    always @(posedge p22_spi_vccio1 or posedge p24_vpp_2v5)
        if (p5_vcc !== 1'b1 || p30_vcc !== 1'b1) $fatal(1, "FAIL  U1：%0t，3.3 V 比 1.2 V 先来了，次序反了", $realtime);
    always @(power or p8_creset_b) begin
        if (!power) begin
            seen_low = 1'b0;
            armed    = 1'b0;
        end else if (p8_creset_b === 1'b0) begin
            seen_low = 1'b1;
            armed    = 1'b0;
            t_low    = $realtime;
        end else if (p8_creset_b === 1'b1) begin
            if (!seen_low)                   $display("U1：%0t，电源稳了，CRESET_B 却已经是高的：没有人给它复位，它不会开始配置", $realtime);
            else if ($realtime - t_low >= 200.0) armed = 1'b1;
        end else
            armed = 1'b0;
    end

    // ── 配置 ──
    logic       cdone = 1'b0, user = 1'b0, user_spi = 1'b0, master = 1'b0;     // user、user_spi：普通引脚、四根 SPI 线交给设计了
    bit         nosleep;
    int         round = 0;                                            // 这是第几次配置
    logic       cs_n = 1'b1, sck = 1'b1, so = 1'b1;
    logic [7:0] want [0:104160];
    logic [31:0] window;
    logic [7:0] b;
    bit         full, compare, preamble;
    string      path;
    int         n_bytes;
    initial begin
        nosleep = $test$plusargs("nosleep") != 0;
        full    = $test$plusargs("fullconfig") != 0;
        compare = $value$plusargs("bitstream=%s", path) != 0;
        if (compare) $readmemh(path, want);
    end
    task automatic byte_out(input logic [7:0] d);                     // 模式 3：时钟平时是高的，下降沿换数据，上升沿采样
        for (int i = 7; i >= 0; i--) begin
            sck = 1'b0;
            so  = d[i];
            #(BIT / 2.0);
            sck = 1'b1;
            #(BIT / 2.0);
        end
    endtask
    task automatic byte_in();
        for (int i = 7; i >= 0; i--) begin
            sck = 1'b0;
            #(BIT / 2.0);
            b[i] = p17_iob_33b_spi_si;
            sck = 1'b1;
            #(BIT / 2.0);
        end
    endtask
    always begin : configure
        cdone = 1'b0; user = 1'b0; user_spi = 1'b0; master = 1'b0; cs_n = 1'b1; sck = 1'b1; so = 1'b1;
        wait (!reset);
        #(1_000.0);
        if (p16_iob_35b_spi_ss !== 1'b1) begin
            $display("U1：复位松开的时候 SPI_SS 不是高电平（%b），当从设备等别人来配置", p16_iob_35b_spi_ss);
            @(posedge reset);
        end else begin
            #(CLEAR);
            master = 1'b1;
            #(BIT);
            cs_n = 1'b0; #(BIT); byte_out(8'hab); #(BIT); cs_n = 1'b1;
            #(10_000.0);
            cs_n = 1'b0; #(BIT); byte_out(8'h0b); byte_out(8'h00); byte_out(8'h00); byte_out(8'h00); byte_out(8'h00);
            preamble = 1'b0;
            window   = 32'd0;
            n_bytes  = full ? 104161 : 256;
            for (int i = 0; i < n_bytes; i++) begin
                byte_in();
                window = {window[23:0], b};
                if (window === 32'h7e_aa_99_7e) preamble = 1'b1;
                if (compare && b !== want[i]) begin
                    $display("U1：位流的第 %0d 个字节读到 %h，应该是 %h", i, b, want[i]);
                    preamble = 1'b0;
                    i = n_bytes;
                end
            end
            #(BIT); cs_n = 1'b1;
            if (!preamble) begin
                $display("U1：flash 开头没有读到正确的位流，CDONE 不会亮");
                @(posedge reset);
            end else begin
                if (!nosleep) begin #(BIT); cs_n = 1'b0; #(BIT); byte_out(8'hb9); #(BIT); cs_n = 1'b1; end
                #(BIT);
                round++;
                if (round > ROUNDS) $fatal(1, "FAIL  U1：第 %0d 次配置了，只预备了 %0d 份设计：把 ROUNDS 改大", round, ROUNDS);
                cdone = 1'b1;
                for (int i = 0; i < 49; i++) begin
                    if (i == 17) user = 1'b1;
                    sck = 1'b0; #(BIT / 2.0); sck = 1'b1; #(BIT / 2.0);
                end
                master   = 1'b0;
                user_spi = 1'b1;
                @(posedge reset);
            end
        end
    end
    always @(posedge reset) begin                                     // 随时可能按下复位键：从头再来
        disable configure;
        cdone = 1'b0; user = 1'b0; user_spi = 1'b0; master = 1'b0; cs_n = 1'b1; sck = 1'b1; so = 1'b1;
    end
    assign p7_cdone           = (power && !cdone) ? 1'b0 : 1'bz;
    assign p14_iob_32a_spi_so = master ? so   : 1'bz;
    assign p15_iob_34a_spi_sck = master ? sck : 1'bz;
    assign p16_iob_35b_spi_ss = master ? cs_n : 1'bz;

    // ── 引脚 ── 交给设计之前只有很弱的上拉；交给设计之后，每根都是直通的。
    // 只进、只出的脚写成单方向的 assign，能进能出的才用双向的开关 tranif1：开关会把两边的线拴成一片，
    // 时钟也这样接的话，它每跳一下，仿真器都要把整片重算一遍，整块板慢一倍还多
    assign (highz0, weak1) p2_iob_6a           = (power && !user) ? 1'b1 : 1'bz;
    assign (highz0, weak1) p3_iob_9b           = (power && !user) ? 1'b1 : 1'bz;
    assign (highz0, weak1) p4_iob_8a           = (power && !user) ? 1'b1 : 1'bz;
    assign (highz0, weak1) p6_iob_13b          = (power && !user) ? 1'b1 : 1'bz;
    assign (highz0, weak1) p9_iob_16a          = (power && !user) ? 1'b1 : 1'bz;
    assign (highz0, weak1) p10_iob_18a         = (power && !user) ? 1'b1 : 1'bz;
    assign (highz0, weak1) p11_iob_20a         = (power && !user) ? 1'b1 : 1'bz;
    assign (highz0, weak1) p12_iob_22a         = (power && !user) ? 1'b1 : 1'bz;
    assign (highz0, weak1) p13_iob_24a         = (power && !user) ? 1'b1 : 1'bz;
    assign (highz0, weak1) p14_iob_32a_spi_so  = (power && !user_spi) ? 1'b1 : 1'bz;
    assign (highz0, weak1) p15_iob_34a_spi_sck = (power && !user_spi) ? 1'b1 : 1'bz;
    assign (highz0, weak1) p16_iob_35b_spi_ss  = (power && !user_spi) ? 1'b1 : 1'bz;
    assign (highz0, weak1) p17_iob_33b_spi_si  = (power && !user_spi) ? 1'b1 : 1'bz;
    assign (highz0, weak1) p18_iob_31b         = (power && !user) ? 1'b1 : 1'bz;
    assign (highz0, weak1) p19_iob_29b         = (power && !user) ? 1'b1 : 1'bz;
    assign (highz0, weak1) p20_iob_25b_g3      = (power && !user) ? 1'b1 : 1'bz;
    assign (highz0, weak1) p21_iob_23b         = (power && !user) ? 1'b1 : 1'bz;
    assign (highz0, weak1) p23_iot_37a         = (power && !user) ? 1'b1 : 1'bz;
    assign (highz0, weak1) p25_iot_36b         = (power && !user) ? 1'b1 : 1'bz;
    assign (highz0, weak1) p26_iot_39a         = (power && !user) ? 1'b1 : 1'bz;
    assign (highz0, weak1) p27_iot_38b         = (power && !user) ? 1'b1 : 1'bz;
    assign (highz0, weak1) p28_iot_41a         = (power && !user) ? 1'b1 : 1'bz;
    assign (highz0, weak1) p31_iot_42b         = (power && !user) ? 1'b1 : 1'bz;
    assign (highz0, weak1) p32_iot_43a         = (power && !user) ? 1'b1 : 1'bz;
    assign (highz0, weak1) p34_iot_44b         = (power && !user) ? 1'b1 : 1'bz;
    assign (highz0, weak1) p35_iot_46b_g0      = (power && !user) ? 1'b1 : 1'bz;
    assign (highz0, weak1) p36_iot_48b         = (power && !user) ? 1'b1 : 1'bz;
    assign (highz0, weak1) p37_iot_45a_g1      = (power && !user) ? 1'b1 : 1'bz;
    assign (highz0, weak1) p38_iot_50b         = (power && !user) ? 1'b1 : 1'bz;
    assign (highz0, weak1) p42_iot_51a         = (power && !user) ? 1'b1 : 1'bz;
    assign (highz0, weak1) p43_iot_49a         = (power && !user) ? 1'b1 : 1'bz;
    assign (highz0, weak1) p44_iob_3b_g6       = (power && !user) ? 1'b1 : 1'bz;
    assign (highz0, weak1) p45_iob_5b          = (power && !user) ? 1'b1 : 1'bz;
    assign (highz0, weak1) p46_iob_0a          = (power && !user) ? 1'b1 : 1'bz;
    assign (highz0, weak1) p47_iob_2a          = (power && !user) ? 1'b1 : 1'bz;
    assign (highz0, weak1) p48_iob_4a          = (power && !user) ? 1'b1 : 1'bz;
    for (genvar k = 0; k < ROUNDS; k++) begin : g_round
        wire now = user && (round == k + 1), now_spi = user_spi && (round == k + 1);
        wire BTN_UP_N, BTN_DOWN_N, BTN_LEFT_N, UART_RX, UART_TX, BTN_RIGHT_N, BTN_A_N, QSPI_IO2, QSPI_IO3;
        wire QSPI_IO0, QSPI_SCK, FLASH_CS_N, QSPI_IO1, PSRAM_CS_N, SD_CS_N, SD_SCK, SD_MOSI, SD_MISO;
        wire PS2_CLK, PS2_DAT, AUDIO, EXT0, EXT1, EXT2, EXT3, CLK25, EXT4;
        wire EXT5, VGA_VS, LED_R_N, LED_G_N, LED_B_N, VGA_HS, VGA_B0, VGA_B1, VGA_G0;
        wire VGA_G1, VGA_R0, VGA_R1;
        assign BTN_UP_N            = now ? p2_iob_6a : 1'bz;
        assign BTN_DOWN_N          = now ? p3_iob_9b : 1'bz;
        assign BTN_LEFT_N          = now ? p4_iob_8a : 1'bz;
        assign UART_RX             = now ? p6_iob_13b : 1'bz;
        assign p9_iob_16a          = now ? UART_TX : 1'bz;
        assign BTN_RIGHT_N         = now ? p10_iob_18a : 1'bz;
        assign BTN_A_N             = now ? p11_iob_20a : 1'bz;
        tranif1 u_qspi_io2     (p12_iob_22a, QSPI_IO2, now);
        tranif1 u_qspi_io3     (p13_iob_24a, QSPI_IO3, now);
        tranif1 u_qspi_io0     (p14_iob_32a_spi_so, QSPI_IO0, now_spi);
        assign p15_iob_34a_spi_sck = now_spi ? QSPI_SCK : 1'bz;
        assign p16_iob_35b_spi_ss  = now_spi ? FLASH_CS_N : 1'bz;
        tranif1 u_qspi_io1     (p17_iob_33b_spi_si, QSPI_IO1, now_spi);
        assign p18_iob_31b         = now ? PSRAM_CS_N : 1'bz;
        assign p19_iob_29b         = now ? SD_CS_N : 1'bz;
        assign p20_iob_25b_g3      = now ? SD_SCK : 1'bz;
        assign p21_iob_23b         = now ? SD_MOSI : 1'bz;
        assign SD_MISO             = now ? p23_iot_37a : 1'bz;
        tranif1 u_ps2_clk      (p25_iot_36b, PS2_CLK, now);
        tranif1 u_ps2_dat      (p26_iot_39a, PS2_DAT, now);
        assign p27_iot_38b         = now ? AUDIO : 1'bz;
        tranif1 u_ext0         (p28_iot_41a, EXT0, now);
        tranif1 u_ext1         (p31_iot_42b, EXT1, now);
        tranif1 u_ext2         (p32_iot_43a, EXT2, now);
        tranif1 u_ext3         (p34_iot_44b, EXT3, now);
        assign CLK25               = now ? p35_iot_46b_g0 : 1'bz;
        tranif1 u_ext4         (p36_iot_48b, EXT4, now);
        tranif1 u_ext5         (p37_iot_45a_g1, EXT5, now);
        assign p38_iot_50b         = now ? VGA_VS : 1'bz;
        assign p39_rgb0            = now ? LED_R_N : 1'bz;
        assign p40_rgb1            = now ? LED_G_N : 1'bz;
        assign p41_rgb2            = now ? LED_B_N : 1'bz;
        assign p42_iot_51a         = now ? VGA_HS : 1'bz;
        assign p43_iot_49a         = now ? VGA_B0 : 1'bz;
        assign p44_iob_3b_g6       = now ? VGA_B1 : 1'bz;
        assign p45_iob_5b          = now ? VGA_G0 : 1'bz;
        assign p46_iob_0a          = now ? VGA_G1 : 1'bz;
        assign p47_iob_2a          = now ? VGA_R0 : 1'bz;
        assign p48_iob_4a          = now ? VGA_R1 : 1'bz;
        g1_fpga u_design (
            .BTN_UP_N(BTN_UP_N), .BTN_DOWN_N(BTN_DOWN_N), .BTN_LEFT_N(BTN_LEFT_N), .UART_RX(UART_RX), .UART_TX(UART_TX),
            .BTN_RIGHT_N(BTN_RIGHT_N), .BTN_A_N(BTN_A_N), .QSPI_IO2(QSPI_IO2), .QSPI_IO3(QSPI_IO3), .QSPI_IO0(QSPI_IO0),
            .QSPI_SCK(QSPI_SCK), .FLASH_CS_N(FLASH_CS_N), .QSPI_IO1(QSPI_IO1), .PSRAM_CS_N(PSRAM_CS_N), .SD_CS_N(SD_CS_N),
            .SD_SCK(SD_SCK), .SD_MOSI(SD_MOSI), .SD_MISO(SD_MISO), .PS2_CLK(PS2_CLK), .PS2_DAT(PS2_DAT),
            .AUDIO(AUDIO), .EXT0(EXT0), .EXT1(EXT1), .EXT2(EXT2), .EXT3(EXT3),
            .CLK25(CLK25 && now), .EXT4(EXT4), .EXT5(EXT5), .VGA_VS(VGA_VS), .LED_R_N(LED_R_N),
            .LED_G_N(LED_G_N), .LED_B_N(LED_B_N), .VGA_HS(VGA_HS), .VGA_B0(VGA_B0), .VGA_B1(VGA_B1),
            .VGA_G0(VGA_G0), .VGA_G1(VGA_G1), .VGA_R0(VGA_R0), .VGA_R1(VGA_R1)
        );
    end
endmodule
