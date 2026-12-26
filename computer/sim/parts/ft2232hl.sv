// U4：USB 桥 FT2232HL，LQFP-64，连同 USB 线那头的电脑。每只脚一个端口，次序就是引脚的编号。
// 依据：FTDI FT2232H 数据手册；引脚编号另外照 FTDI 自己的 FT2232H Mini Module 的原理图（FT_000114，1.7 版）核对过。
//   通道 B  串口：38 号脚 BDBUS0 是它的 TXD，39 号脚 BDBUS1 是 RXD。    测试台用  U4.console.send_text(…)、U4.console.expect_text(…)
//   通道 A  烧写 flash，就像电脑上运行 iceprog：                        测试台用  U4.program_file("映像.bin", 24'h10_0000)
//           16 SCK  17 MOSI  18 MISO  21 CS  23 看 CDONE  24 CRESET。CS 和 CRESET 只拉低或者松手，要靠外面的上拉电阻
// 没有运行 iceprog 的时候，通道 A 是另一个串口：16、18、21 三只脚（TXD、RTS#、DTR#）一直推着高电平。
// 直接接在 QSPI 总线上的话，机器一跑起来两边就打架，所以板子上隔着一片 74LVC125，只在复位的时候打开。
`timescale 1ns/1ps
module ft2232hl #(
    parameter int      BAUD = 38_400,
    parameter bit      SHOW = 1'b1,                          // 串口收到的字打印出来
    parameter realtime HALF = 83.0                           // 烧写时半个时钟：6 MHz，iceprog 平时用的
) (
    input  wire p1_gnd,       input  wire p2_osci,      output wire p3_osco,      input  wire p4_vphy,
    input  wire p5_gnd,       inout  wire p6_ref,       inout  wire p7_dm,        inout  wire p8_dp,
    input  wire p9_vpll,      input  wire p10_agnd,     input  wire p11_gnd,      input  wire p12_vcore,
    input  wire p13_test,     input  wire p14_reset_n,  input  wire p15_gnd,      inout  wire p16_adbus0,
    inout  wire p17_adbus1,   inout  wire p18_adbus2,   inout  wire p19_adbus3,   input  wire p20_vccio,
    inout  wire p21_adbus4,   inout  wire p22_adbus5,   inout  wire p23_adbus6,   inout  wire p24_adbus7,
    input  wire p25_gnd,      inout  wire p26_acbus0,   inout  wire p27_acbus1,   inout  wire p28_acbus2,
    inout  wire p29_acbus3,   inout  wire p30_acbus4,   input  wire p31_vccio,    inout  wire p32_acbus5,
    inout  wire p33_acbus6,   inout  wire p34_acbus7,   input  wire p35_gnd,      output wire p36_suspend_n,
    input  wire p37_vcore,    inout  wire p38_bdbus0,   inout  wire p39_bdbus1,   inout  wire p40_bdbus2,
    inout  wire p41_bdbus3,   input  wire p42_vccio,    inout  wire p43_bdbus4,   inout  wire p44_bdbus5,
    inout  wire p45_bdbus6,   inout  wire p46_bdbus7,   input  wire p47_gnd,      inout  wire p48_bcbus0,
    output wire p49_vregout,  input  wire p50_vregin,   input  wire p51_gnd,      inout  wire p52_bcbus1,
    inout  wire p53_bcbus2,   inout  wire p54_bcbus3,   inout  wire p55_bcbus4,   input  wire p56_vccio,
    inout  wire p57_bcbus5,   inout  wire p58_bcbus6,   inout  wire p59_bcbus7,   output wire p60_pwren_n,
    inout  wire p61_eedata,   output wire p62_eeclk,    output wire p63_eecs,     input  wire p64_vcore
);
    // ── 电源 ── 自带一个 1.8 V 的稳压器：49 号脚送出来，要在板上接回 12、37、64
    wire supplies = (p4_vphy === 1'b1) && (p9_vpll === 1'b1) && (p50_vregin === 1'b1) &&
                    ({p20_vccio, p31_vccio, p42_vccio, p56_vccio} === 4'hf) && (p10_agnd === 1'b0) && (p13_test === 1'b0) &&
                    ({p1_gnd, p5_gnd, p11_gnd, p15_gnd, p25_gnd, p35_gnd, p47_gnd, p51_gnd} === 8'h00);
    assign p49_vregout = (p50_vregin === 1'b1) ? 1'b1 : 1'bz;
    wire power = supplies && ({p12_vcore, p37_vcore, p64_vcore} === 3'b111) && (p14_reset_n === 1'b1);

    // ── USB 那一侧 ── 真的协议不仿真，只做插上的那一下：把 D+ 拉高，电脑就知道来了一个设备。D+、D− 接反了，在插座上就看得出来
    assign (pull1, highz0) p8_dp = power ? 1'b1 : 1'bz;
    assign p60_pwren_n   = power ? 1'b0 : 1'bz;
    assign p36_suspend_n = power ? 1'b1 : 1'bz;
    assign p3_osco = !p2_osci;
    assign {p62_eeclk, p63_eecs} = 2'bzz;                    // 没有接 EEPROM：用出厂的设置，两个通道都是串口

    // ── 通道 B ──
    wire txd;
    assign p38_bdbus0 = power ? txd : 1'bz;
    usb_uart #(.BAUD(BAUD), .SHOW(SHOW)) console (.txd(txd), .rxd(power ? p39_bdbus1 : 1'b1));

    // ── 通道 A ──
    logic spi = 1'b0, sck = 1'b0, mosi = 1'b0, cs_low = 1'b0, creset_low = 1'b0;             // spi：iceprog 正在运行
    assign p16_adbus0 = !power ? 1'bz : spi ? sck : 1'b1;
    assign p17_adbus1 = (power && spi) ? mosi : 1'bz;
    assign p18_adbus2 = (power && !spi) ? 1'b1 : 1'bz;
    assign p21_adbus4 = !power ? 1'bz : !spi ? 1'b1 : cs_low ? 1'b0 : 1'bz;
    assign p24_adbus7 = (power && spi && creset_low) ? 1'b0 : 1'bz;

    logic [7:0] q;
    task automatic xfer(input logic [7:0] d);                // 送一个字节，同时收一个到 q
        for (int i = 7; i >= 0; i--) begin
            mosi = d[i];
            #(HALF) sck = 1'b1;
            q[i] = p18_adbus2;
            #(HALF) sck = 1'b0;
        end
    endtask
    task automatic start(input logic [7:0] op);
        cs_low = 1'b1;
        xfer(op);
    endtask
    task automatic stop();
        #(HALF) cs_low = 1'b0;
        #(HALF * 2.0);
    endtask
    task automatic address(input logic [23:0] a);
        begin xfer(a[23:16]); xfer(a[15:8]); xfer(a[7:0]); end
    endtask
    task automatic flash_wait();
        do begin start(8'h05); xfer(8'h00); stop(); end while (q[0] !== 1'b0);
    endtask

    logic [23:0] id;
    task automatic program_open();                           // 拉住复位，叫醒 flash，看看是谁
        begin
            if (!power) $fatal(1, "FAIL  USB 桥没有电，或者没有复位好");
            creset_low = 1'b1;
            spi        = 1'b1;
            #(10_000.0);
            if (p23_adbus6 !== 1'b0) $fatal(1, "FAIL  烧写：拉低了 CRESET，CDONE 却没有灭（%b）", p23_adbus6);
            start(8'hab); stop();
            #(10_000.0);
            start(8'h9f);
            xfer(8'h00); id[23:16] = q; xfer(8'h00); id[15:8] = q; xfer(8'h00); id[7:0] = q;
            stop();
            if (id !== 24'hef4018) $fatal(1, "FAIL  烧写：flash 的 ID 读到 %h，应该是 ef4018", id);
        end
    endtask
    task automatic program_close();                          // 让 flash 睡觉，松开复位，机器自己起来
        begin
            start(8'hb9); stop();
            #(10_000.0);
            spi        = 1'b0;
            creset_low = 1'b0;
        end
    endtask
    logic [7:0] image [0:1048575];
    task automatic program_file(input string file, input logic [23:0] at);      // 一个 .bin，写在从 at 开始的地方，再读回来比较
        int fd, n;
        begin
            fd = $fopen(file, "rb");
            if (fd == 0) $fatal(1, "FAIL  烧写：打不开 %s", file);
            n = $fread(image, fd);
            $fclose(fd);
            program_open();
            for (int a = 0; a < n; a += 65536) begin
                start(8'h06); stop();
                start(8'hd8); address(at + 24'(a)); stop();
                flash_wait();
            end
            for (int a = 0; a < n; a += 256) begin
                start(8'h06); stop();
                start(8'h02); address(at + 24'(a));
                for (int i = a; i < a + 256 && i < n; i++) xfer(image[i]);
                stop();
                flash_wait();
            end
            start(8'h03); address(at);
            for (int i = 0; i < n; i++) begin
                xfer(8'h00);
                if (q !== image[i]) $fatal(1, "FAIL  烧写：第 %0d 个字节读回来是 %h，写的是 %h", i, q, image[i]);
            end
            stop();
            program_close();
            $display("[烧写：flash 的 ID 是 %h，从 %h 起写了 %0d 个字节，读回来都对]", id, at, n);
        end
    endtask
endmodule
