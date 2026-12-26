// hello 的测试台：站在芯片外面，只碰焊盘。RTL 和布完线的网表用同一份。
// 查五件事：串口真的发出 hello, chip；按键管得住灯；VGA 的行同步 32 µs 一次；碰任何一个输入脚，EXT5 都翻；
// 按住复位时，连着 flash 的几根线都松开了。
`timescale 1ns / 1ps
module tb;
    localparam real BIT = 217 * 40.0;           // 串口一位多长，ns
    logic        clk = 0, rst_n = 1, rx = 1, miso = 1;
    logic [4:0]  btn_n = '1;                    // 上 下 左 右 A
    logic [1:0]  ps2 = '1;
    logic [3:0]  ext = '1, qio = '1;

    // 芯片的引脚全是双向的，测试台这一边要用 wire 去接
    wire       clk_w = clk, rst_w = rst_n, rx_w = rx, miso_w = miso;
    wire [4:0] btn_w = btn_n;
    wire [1:0] ps2_w = ps2;
    wire [3:0] ext_w = ext, qio_w = qio;
    wire       tx, done, led_r, led_g, led_b, vs, hs, ext4, ext5, sck, fcs, pcs, scs, ssck, mosi, audio;
    wire [5:0] rgb;
    pullup (done); pullup (led_r); pullup (led_g); pullup (led_b);          // 板子上的上拉电阻

    chip_top dut (
        .CLK25(clk_w), .RST_N(rst_w), .UART_RX(rx_w), .UART_TX(tx), .DONE(done), .AUDIO(audio),
        .BTN_UP_N(btn_w[4]), .BTN_DOWN_N(btn_w[3]), .BTN_LEFT_N(btn_w[2]), .BTN_RIGHT_N(btn_w[1]), .BTN_A_N(btn_w[0]),
        .QSPI_IO0(qio_w[0]), .QSPI_IO1(qio_w[1]), .QSPI_IO2(qio_w[2]), .QSPI_IO3(qio_w[3]), .QSPI_SCK(sck), .FLASH_CS_N(fcs), .PSRAM_CS_N(pcs),
        .SD_CS_N(scs), .SD_SCK(ssck), .SD_MOSI(mosi), .SD_MISO(miso_w), .PS2_CLK(ps2_w[0]), .PS2_DAT(ps2_w[1]),
        .EXT0(ext_w[0]), .EXT1(ext_w[1]), .EXT2(ext_w[2]), .EXT3(ext_w[3]), .EXT4(ext4), .EXT5(ext5),
        .VGA_VS(vs), .VGA_HS(hs), .VGA_R1(rgb[5]), .VGA_R0(rgb[4]), .VGA_G1(rgb[3]), .VGA_G0(rgb[2]), .VGA_B1(rgb[1]), .VGA_B0(rgb[0]),
        .LED_R_N(led_r), .LED_G_N(led_g), .LED_B_N(led_b));

    always #20 clk = !clk;                      // 25 MHz

    int errors = 0, lines = 0;
    task automatic want(input logic got, input logic exp, input string what);
        if (got !== exp) begin
            errors++;
            $display("  错：%s 是 %b，应当是 %b（%0t ns）", what, got, exp, $time);
        end
    endtask

    // 串口：等起始位，在每一位的中间取样
    string      line = "";
    logic [7:0] c;
    initial forever begin
        @(negedge tx);
        #(1.5 * BIT);
        for (int i = 0; i < 8; i++) begin
            c[i] = tx;
            #(BIT);
        end
        want(tx, 1'b1, "停止位");
        if (c == 8'h0a) begin
            $display("串口：%s", line);
            if (line != "hello, chip") errors++;
            lines++;
            line = "";
        end else if (c != 8'h0d) line = {line, $sformatf("%c", c)};
    end

    int  hs_n = 0;
    real hs_t = 0, hs_gap = 0;
    always @(negedge hs) begin
        if (hs_n > 0) hs_gap = $realtime - hs_t;
        hs_t = $realtime;
        hs_n++;
    end

    logic was;
    initial begin
        #100 rst_n = 0;
        #205 want(done, 1'b0, "复位时的 DONE");
        want(sck, 1'bz, "复位时的 QSPI_SCK");
        want(fcs, 1'bz, "复位时的 FLASH_CS_N");
        want(pcs, 1'bz, "复位时的 PSRAM_CS_N");
        rst_n = 1;
        repeat (8) @(negedge clk);
`ifdef WITH_SRAM
        want(done, 1'b0, "SRAM 自检还没做完时的 DONE");
        repeat (4 * 512) @(negedge clk);
`endif
        want(done, 1'b1, "准备好以后的 DONE");
        want(fcs & pcs & scs, 1'b1, "三个片选");
        want(led_r & led_g & led_b, 1'b1, "没有按键时的三盏灯");
        btn_n[3] = 0; repeat (6) @(negedge clk); want(led_r, 1'b0, "按下“下”，红灯"); btn_n[3] = 1;
        btn_n[2] = 0; repeat (6) @(negedge clk); want(led_g, 1'b0, "按下“左”，绿灯"); btn_n[2] = 1;
        btn_n[1] = 0; repeat (6) @(negedge clk); want(led_b, 1'b0, "按下“右”，蓝灯"); btn_n[1] = 1;
        repeat (6) @(negedge clk);
        for (int i = 0; i < 17; i++) begin      // 一根一根地碰输入脚
            was = ext5;
            case (i)
                0, 1, 2, 3, 4: btn_n[i] = 0;
                5, 6, 7, 8:    ext[i-5] = 0;
                9, 10, 11, 12: qio[i-9] = 0;
                13:            rx = 0;
                14:            miso = 0;
                default:       ps2[i-15] = 0;
            endcase
            repeat (6) @(negedge clk);
            want(ext5, !was, $sformatf("碰第 %0d 个输入脚以后的 EXT5", i));
            btn_n = '1; ext = '1; qio = '1; rx = 1; miso = 1; ps2 = '1;
            repeat (6) @(negedge clk);
        end
        wait (lines == 1 && hs_n > 2);
        if (hs_gap < 31999 || hs_gap > 32001) begin
            errors++;
            $display("  错：行同步 %0.1f ns 一次，应当是 32000", hs_gap);
        end
        if (errors == 0) $display("PASS  hello：串口、灯、同步信号、17 个输入脚都对，仿真了 %0.0f µs", $realtime / 1000);
        else             $display("FAIL  hello：%0d 处不对", errors);
        $finish;
    end
    initial #5_000_000 begin
        $display("FAIL  hello：等不到串口的那一行字");
        $finish;
    end
endmodule
