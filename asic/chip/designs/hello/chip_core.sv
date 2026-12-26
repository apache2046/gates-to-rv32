// 第一颗整芯片里装的东西：越小越好，只要每个焊盘都真的有事做。打完线、装上板，哪一根没有接好，看一眼就知道。
//   · 串口隔一阵发一行 hello, chip；
//   · VGA 出八条竖着的彩条，25 MHz 正好是 640 × 480 的像素时钟；
//   · 三个按键各管一盏灯，按住 A 时喇叭响；
//   · EXT4 是心跳，EXT5 是其余所有输入脚的奇偶：碰哪个脚，它都翻一次；
//   · flash、PSRAM、存储卡的片选一直是 1，谁也不去惊动。
// 端口的名字和方向由 ring.py 定，顶层在 ../../gen/chip_top.sv。
module chip_core #(
    parameter int BAUD_DIV = 217,               // 25 MHz ÷ 115200
    parameter int GAP      = 24                 // 两行之间等 2^GAP 个周期，大约 0.7 秒
) (
    input  logic clk25_i, rst_n_i,
    input  logic btn_up_n_i, btn_down_n_i, btn_left_n_i, btn_right_n_i, btn_a_n_i,
    input  logic uart_rx_i,
    output logic uart_tx_o, done_oe,
    input  logic qspi_io0_i, qspi_io1_i, qspi_io2_i, qspi_io3_i,
    output logic qspi_io0_o, qspi_io1_o, qspi_io2_o, qspi_io3_o,
    output logic qspi_io0_oe, qspi_io1_oe, qspi_io2_oe, qspi_io3_oe,
    output logic qspi_sck_o, flash_cs_n_o, psram_cs_n_o, qspi_sck_oe, flash_cs_n_oe, psram_cs_n_oe,
    output logic sd_cs_n_o, sd_sck_o, sd_mosi_o,
    input  logic sd_miso_i,
    input  logic ps2_clk_i, ps2_dat_i,
    output logic ps2_clk_oe, ps2_dat_oe,
    output logic audio_o,
    input  logic ext0_i, ext1_i, ext2_i, ext3_i, ext4_i, ext5_i,
    output logic ext0_o, ext1_o, ext2_o, ext3_o, ext4_o, ext5_o,
    output logic ext0_oe, ext1_oe, ext2_oe, ext3_oe, ext4_oe, ext5_oe,
    output logic vga_vs_o, vga_hs_o, vga_r0_o, vga_r1_o, vga_g0_o, vga_g1_o, vga_b0_o, vga_b1_o,
    output logic led_r_n_oe, led_g_n_oe, led_b_n_oe
);
    // 复位：按下马上生效，松开跟着时钟走。芯片上电时触发器是几没有人知道，全靠这根脚
    logic [1:0] rst_sync;
    logic       rst;
    always_ff @(posedge clk25_i or negedge rst_n_i)
        if (!rst_n_i) rst_sync <= 2'b11;
        else          rst_sync <= {rst_sync[0], 1'b0};
    assign rst = rst_sync[1];

    // 输入脚和我们的时钟没有关系，全都先过两级触发器
    logic [16:0] pins, pins_m, pins_s;
    assign pins = {ext0_i, ext1_i, ext2_i, ext3_i, qspi_io0_i, qspi_io1_i, qspi_io2_i, qspi_io3_i, ps2_clk_i, ps2_dat_i, sd_miso_i, uart_rx_i,
                   btn_up_n_i, btn_down_n_i, btn_left_n_i, btn_right_n_i, btn_a_n_i};
    always_ff @(posedge clk25_i)
        if (rst) {pins_s, pins_m} <= '1;
        else     {pins_s, pins_m} <= {pins_m, pins};

    // ── 串口：13 个字符，每个 10 位（起始位、8 位数据、停止位）──
    localparam int              LEN = 13;
    localparam logic [8*LEN-1:0] MSG = {"hello, chip", 8'h0d, 8'h0a};      // SystemVerilog 的字符串不认识 \r，写了会变成字母 r
    logic [7:0]     div;
    logic [9:0]     frame;
    logic [3:0]     left, idx;                                // 这个字符还剩几位；下一个字符是第几个
    logic [GAP-1:0] gap;
    always_ff @(posedge clk25_i)
        if (rst) begin
            div <= '0; frame <= '1; left <= '0; idx <= '0; gap <= '0;     // 一复位就发第一行
        end else if (left != 0) begin                         // 正在发
            div <= div + 1'b1;
            if (div == 8'(BAUD_DIV - 1)) begin
                div   <= '0;
                frame <= {1'b1, frame[9:1]};
                left  <= left - 1'b1;
            end
        end else if (idx != 4'(LEN)) begin                    // 装下一个字符
            frame <= {1'b1, MSG[8*(LEN - 1 - int'(idx)) +: 8], 1'b0};
            left  <= 4'd10;
            idx   <= idx + 1'b1;
        end else begin                                        // 一行发完，歇一会儿
            gap <= gap + 1'b1;
            if (&gap) idx <= '0;
        end
    assign uart_tx_o = frame[0];

    // ── VGA：每行 800 个像素，每场 525 行，看得见的是 640 × 480 ──
    logic [9:0] x, y;
    logic [6:0] px;                                           // 彩条里的第几个像素，每条 80 个
    logic [2:0] bar;
    logic [5:0] beat;
    always_ff @(posedge clk25_i)
        if (rst) begin
            x <= '0; y <= '0; px <= '0; bar <= '0; beat <= '0;
        end else begin
            x  <= x + 1'b1;
            px <= px + 1'b1;
            if (px == 7'd79) begin
                px  <= '0;
                bar <= bar + 1'b1;
            end
            if (x == 10'd799) begin
                x <= '0; px <= '0; bar <= '0;
                y <= y + 1'b1;
                if (y == 10'd524) begin
                    y    <= '0;
                    beat <= beat + 1'b1;
                end
            end
        end
    always_ff @(posedge clk25_i)
        if (rst) begin
            {vga_hs_o, vga_vs_o} <= 2'b11;
            {vga_r1_o, vga_r0_o, vga_g1_o, vga_g0_o, vga_b1_o, vga_b0_o} <= '0;
        end else begin
            vga_hs_o <= !(x >= 10'd656 && x < 10'd752);
            vga_vs_o <= !(y >= 10'd490 && y < 10'd492);
            {vga_r1_o, vga_r0_o, vga_g1_o, vga_g0_o, vga_b1_o, vga_b0_o}
                <= (x < 10'd640 && y < 10'd480) ? ~{bar[1], bar[1], bar[2], bar[2], bar[0], bar[0]} : '0;       // 白黄青绿紫红蓝黑
        end

    // ── 灯、声音、心跳 ──
    logic odd;
    always_ff @(posedge clk25_i)
        if (rst) odd <= 1'b0;
        else     odd <= ^pins_s;
    assign {led_r_n_oe, led_g_n_oe, led_b_n_oe} = ~pins_s[3:1];      // 下、左、右
    assign audio_o = !pins_s[0] & y[4];                              // 25 MHz ÷ 800 ÷ 32，大约 980 Hz
`ifdef WITH_SRAM                                                     // designs/sram：同一颗芯片，多两块 SRAM
    logic mem_done, mem_ok;
    ramtest u_ramtest (.clk(clk25_i), .rst, .done(mem_done), .ok(mem_ok));
    assign done_oe = !mem_ok;                                        // SRAM 查过是好的才松手，灯亮
`else
    assign done_oe = rst;                                            // 复位一结束就松手，灯亮
`endif
    assign {ext4_o, ext4_oe, ext5_o, ext5_oe} = {beat[5], 1'b1, odd, 1'b1};
    assign {ext0_o, ext1_o, ext2_o, ext3_o, ext0_oe, ext1_oe, ext2_oe, ext3_oe} = '0;

    // ── 还不用的接口：片选为 1，时钟停住，数据线松手。复位的时候连 flash 的时钟和片选也松手，让编程器去写它 ──
    assign {qspi_sck_oe, flash_cs_n_oe, psram_cs_n_oe}        = {3{!rst}};
    assign {flash_cs_n_o, psram_cs_n_o, sd_cs_n_o, sd_mosi_o} = '1;
    assign {qspi_sck_o, sd_sck_o, ps2_clk_oe, ps2_dat_oe}     = '0;
    assign {qspi_io0_o, qspi_io1_o, qspi_io2_o, qspi_io3_o, qspi_io0_oe, qspi_io1_oe, qspi_io2_oe, qspi_io3_oe} = '0;

    logic unused;
`ifdef WITH_SRAM
    assign unused = &{1'b0, ext4_i, ext5_i, mem_done};
`else
    assign unused = &{1'b0, ext4_i, ext5_i};
`endif
endmodule
