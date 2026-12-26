// 变体 F 的顶层：iCE40UP5K-SG48 上的小电脑 G1。端口的名字就是 computer/pins.csv 里的网络名，哪个名字在哪只脚上，
// 由 fpga/pins.py 从那张表生成 .pcf。表里的 RST_N（CRESET_B）和 DONE（CDONE）是 FPGA 配置电路自己的引脚，这里看不见。
//
// 能放手的引脚写成“oe ? 值 : 1'bz”，Yosys 看见它就给这只脚的引脚单元（SB_IO）接上方向控制。
module g1_fpga #(
    parameter ROM_INIT = "computer/rtl/boot.hex",
    parameter FONT     = "computer/rtl/font.hex",
    parameter KEYS     = "computer/rtl/keys.hex"
) (
    input  wire CLK25,
    input  wire BTN_UP_N,
    input  wire BTN_DOWN_N,
    input  wire BTN_LEFT_N,
    input  wire BTN_RIGHT_N,
    input  wire BTN_A_N,
    input  wire UART_RX,
    output wire UART_TX,
    output wire QSPI_SCK,
    output wire FLASH_CS_N,
    output wire PSRAM_CS_N,
    inout  wire QSPI_IO0,
    inout  wire QSPI_IO1,
    inout  wire QSPI_IO2,
    inout  wire QSPI_IO3,
    output wire SD_CS_N,
    output wire SD_SCK,
    output wire SD_MOSI,
    input  wire SD_MISO,
    inout  wire PS2_CLK,
    inout  wire PS2_DAT,
    output wire AUDIO,
    inout  wire EXT0,
    inout  wire EXT1,
    inout  wire EXT2,
    inout  wire EXT3,
    inout  wire EXT4,
    inout  wire EXT5,
    output wire LED_R_N,
    output wire LED_G_N,
    output wire LED_B_N,
    output wire VGA_HS,
    output wire VGA_VS,
    output wire VGA_R0,
    output wire VGA_R1,
    output wire VGA_G0,
    output wire VGA_G1,
    output wire VGA_B0,
    output wire VGA_B1
);
    logic [3:0] q_o, q_oe;
    logic [5:0] e_o, e_oe;
    logic [1:0] k_oe;
    logic [2:0] c_o, c_oe, led;                  // c：QSPI_SCK、FLASH_CS_N、PSRAM_CS_N，只在刚醒来的那一下放手

    assign QSPI_IO0   = q_oe[0] ? q_o[0] : 1'bz;
    assign QSPI_IO1   = q_oe[1] ? q_o[1] : 1'bz;
    assign QSPI_IO2   = q_oe[2] ? q_o[2] : 1'bz;
    assign QSPI_IO3   = q_oe[3] ? q_o[3] : 1'bz;
    assign QSPI_SCK   = c_oe[0] ? c_o[0] : 1'bz;
    assign FLASH_CS_N = c_oe[1] ? c_o[1] : 1'bz;
    assign PSRAM_CS_N = c_oe[2] ? c_o[2] : 1'bz;
    assign EXT0       = e_oe[0] ? e_o[0] : 1'bz;
    assign EXT1       = e_oe[1] ? e_o[1] : 1'bz;
    assign EXT2       = e_oe[2] ? e_o[2] : 1'bz;
    assign EXT3       = e_oe[3] ? e_o[3] : 1'bz;
    assign EXT4       = e_oe[4] ? e_o[4] : 1'bz;
    assign EXT5       = e_oe[5] ? e_o[5] : 1'bz;
    // 开漏：只会拉低，不会推高。39、40、41 脚本来就只能这样用，它们没有往上推的那只晶体管
    assign PS2_CLK    = k_oe[0] ? 1'b0 : 1'bz;
    assign PS2_DAT    = k_oe[1] ? 1'b0 : 1'bz;
    assign LED_R_N    = led[0]  ? 1'b0 : 1'bz;          // 这三只脚里还有恒流源（SB_RGBA_DRV），不用它：电流由板上的电阻定
    assign LED_G_N    = led[1]  ? 1'b0 : 1'bz;
    assign LED_B_N    = led[2]  ? 1'b0 : 1'bz;

    /* verilator lint_off PINCONNECTEMPTY */
    g1_chip #(.CHIP(1'b0), .ROM_INIT(ROM_INIT), .FONT(FONT), .KEYS(KEYS)) u_chip (
        .clk25_i(CLK25), .rst_n_i(1'b1), .done_oe(),
        .btn_up_n_i(BTN_UP_N), .btn_down_n_i(BTN_DOWN_N), .btn_left_n_i(BTN_LEFT_N), .btn_right_n_i(BTN_RIGHT_N),
        .btn_a_n_i(BTN_A_N),
        .uart_rx_i(UART_RX), .uart_tx_o(UART_TX),
        .qspi_sck_o(c_o[0]), .qspi_sck_oe(c_oe[0]),
        .flash_cs_n_o(c_o[1]), .flash_cs_n_oe(c_oe[1]), .psram_cs_n_o(c_o[2]), .psram_cs_n_oe(c_oe[2]),
        .qspi_io0_i(QSPI_IO0), .qspi_io0_o(q_o[0]), .qspi_io0_oe(q_oe[0]),
        .qspi_io1_i(QSPI_IO1), .qspi_io1_o(q_o[1]), .qspi_io1_oe(q_oe[1]),
        .qspi_io2_i(QSPI_IO2), .qspi_io2_o(q_o[2]), .qspi_io2_oe(q_oe[2]),
        .qspi_io3_i(QSPI_IO3), .qspi_io3_o(q_o[3]), .qspi_io3_oe(q_oe[3]),
        .sd_cs_n_o(SD_CS_N), .sd_sck_o(SD_SCK), .sd_mosi_o(SD_MOSI), .sd_miso_i(SD_MISO),
        .ps2_clk_i(PS2_CLK), .ps2_clk_oe(k_oe[0]), .ps2_dat_i(PS2_DAT), .ps2_dat_oe(k_oe[1]), .audio_o(AUDIO),
        .ext0_i(EXT0), .ext0_o(e_o[0]), .ext0_oe(e_oe[0]), .ext1_i(EXT1), .ext1_o(e_o[1]), .ext1_oe(e_oe[1]),
        .ext2_i(EXT2), .ext2_o(e_o[2]), .ext2_oe(e_oe[2]), .ext3_i(EXT3), .ext3_o(e_o[3]), .ext3_oe(e_oe[3]),
        .ext4_i(EXT4), .ext4_o(e_o[4]), .ext4_oe(e_oe[4]), .ext5_i(EXT5), .ext5_o(e_o[5]), .ext5_oe(e_oe[5]),
        .led_r_n_oe(led[0]), .led_g_n_oe(led[1]), .led_b_n_oe(led[2]),
        .vga_hs_o(VGA_HS), .vga_vs_o(VGA_VS), .vga_r0_o(VGA_R0), .vga_r1_o(VGA_R1),
        .vga_g0_o(VGA_G0), .vga_g1_o(VGA_G1), .vga_b0_o(VGA_B0), .vga_b1_o(VGA_B1)
    );
    /* verilator lint_on PINCONNECTEMPTY */
endmodule
