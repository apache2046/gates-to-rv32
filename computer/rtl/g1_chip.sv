// g1_chip：小电脑 G1 的整颗芯片，只差外面那一圈焊盘。两种变体用的是同一份：
//   CHIP = 1   变体 C，自己的芯片。asic/chip/ 把焊盘环套在它外面
//   CHIP = 0   变体 F，装进 iCE40UP5K。g1_fpga.sv 把 FPGA 的引脚单元套在它外面
//
// 端口和 computer/pins.csv 一一对应。x 是那里的网络名，写成小写；一个引脚拆成几根线，看 dir 那一列：
//   in    x_i                引脚上的值
//   out   x_o                要送出去的值
//   io    x_i  x_o  x_oe     oe 是 1 才往外送
//   od    x_oe               开漏：oe 是 1 就拉低，是 0 就松手，靠板子上的电阻拉高。键盘的两根还有 x_i
// 只有一处多出来的：连着 flash 的三根输出（qspi_sck、flash_cs_n、psram_cs_n）也有 x_oe。按住复位键的时候芯片把 flash 的
// 每一根线都放开，外面的编程器才能去写它，和配置之前的 FPGA 一样。
module g1_chip #(
    parameter bit CHIP       = 1'b1,
    parameter     ROM_INIT   = "computer/rtl/boot.hex",      // 启动 ROM 的内容，$readmemh，1024 个字
    parameter     FONT       = "computer/rtl/font.hex",      // 字库，2048 个字节
    parameter     KEYS       = "computer/rtl/keys.hex",      // 扫描码 → 字符，512 个字节
    // 只对变体 C 有用：cache 和分支预测器有多大
    parameter int IC_BYTES   = 4096,
    parameter int DC_BYTES   = 4096,
    parameter int WAYS       = 2,
    parameter int LINE_BYTES = 32,
    parameter int BTB        = 64,
    parameter int PHT        = 256
) (
    // 时钟、复位、“准备好了”
    input  logic clk25_i,
    input  logic rst_n_i,
    output logic done_oe,
    // 按键，按下是 0
    input  logic btn_up_n_i,
    input  logic btn_down_n_i,
    input  logic btn_left_n_i,
    input  logic btn_right_n_i,
    input  logic btn_a_n_i,
    // 串口
    input  logic uart_rx_i,
    output logic uart_tx_o,
    // flash 和 PSRAM
    output logic qspi_sck_o,
    output logic qspi_sck_oe,
    output logic flash_cs_n_o,
    output logic flash_cs_n_oe,
    output logic psram_cs_n_o,
    output logic psram_cs_n_oe,
    input  logic qspi_io0_i,
    output logic qspi_io0_o,
    output logic qspi_io0_oe,
    input  logic qspi_io1_i,
    output logic qspi_io1_o,
    output logic qspi_io1_oe,
    input  logic qspi_io2_i,
    output logic qspi_io2_o,
    output logic qspi_io2_oe,
    input  logic qspi_io3_i,
    output logic qspi_io3_o,
    output logic qspi_io3_oe,
    // 存储卡
    output logic sd_cs_n_o,
    output logic sd_sck_o,
    output logic sd_mosi_o,
    input  logic sd_miso_i,
    // 键盘
    input  logic ps2_clk_i,
    output logic ps2_clk_oe,
    input  logic ps2_dat_i,
    output logic ps2_dat_oe,
    // 声音
    output logic audio_o,
    // 扩展口。变体 C 上 EXT0 – EXT3 开机时是 JTAG 的 TCK、TMS、TDI、TDO
    input  logic ext0_i,
    output logic ext0_o,
    output logic ext0_oe,
    input  logic ext1_i,
    output logic ext1_o,
    output logic ext1_oe,
    input  logic ext2_i,
    output logic ext2_o,
    output logic ext2_oe,
    input  logic ext3_i,
    output logic ext3_o,
    output logic ext3_oe,
    input  logic ext4_i,
    output logic ext4_o,
    output logic ext4_oe,
    input  logic ext5_i,
    output logic ext5_o,
    output logic ext5_oe,
    // 三色灯，拉低亮
    output logic led_r_n_oe,
    output logic led_g_n_oe,
    output logic led_b_n_oe,
    // 显示
    output logic vga_hs_o,
    output logic vga_vs_o,
    output logic vga_r0_o,
    output logic vga_r1_o,
    output logic vga_g0_o,
    output logic vga_g1_o,
    output logic vga_b0_o,
    output logic vga_b1_o
);
    // ───────────────────────── 时钟与复位 ─────────────────────────
    // clk_pix 是引脚上的 25 MHz，终端用它。clk 给处理器、总线、外设：变体 C 就是同一根，变体 F 是它的一半。
    // 软件可以要求重启（关机口写 0x7777）：只复位 clk 那一边。终端是另一台机器，它不跟着重启，屏幕上的字还在
    logic clk_pix, clk, rst, rst_pix, awake, reboot, started;
    assign clk_pix = clk25_i;
    if (CHIP) begin : g_c
        // RST_N 随时可能按下：立刻生效，不等时钟；松开则要和时钟对齐，不然几万只触发器会有先有后。
        // 所有能放开的引脚都看 awake：一按复位，芯片马上放开它们，哪怕时钟停着
        logic [2:0] sync;
        always_ff @(posedge clk_pix or negedge rst_n_i)
            if (!rst_n_i) sync <= 3'b000;
            else          sync <= {sync[1:0], 1'b1};
        assign awake = sync[2];
        assign clk   = clk_pix;

        // 里面的触发器都用同步复位，复位要保持几个周期。先松开终端，再松开处理器
        logic [5:0] cnt;
        always_ff @(posedge clk or negedge awake)
            if (!awake) begin
                cnt     <= 6'd0;
                rst     <= 1'b1;
                rst_pix <= 1'b1;
            end else begin
                if (reboot)         cnt <= 6'd0;
                else if (cnt != '1) cnt <= cnt + 6'd1;
                rst <= reboot || (cnt != '1);
                if (cnt[4]) rst_pix <= 1'b0;
            end
        // DONE 不理会软件重启，只听 RST_N 的
        always_ff @(posedge clk or negedge rst_n_i)
            if (!rst_n_i)     done_oe <= 1'b1;
            else if (started) done_oe <= 1'b0;
    end else begin : g_f
        // FPGA 装完位流，每只触发器都是声明里写的初值（没有写的是 0），por.sv 靠的就是这个。
        // 这里没有复位引脚可用：CRESET_B 是配置电路专用的。
        // 复位要等 clk 的第一个沿才起作用，片选再下一个沿才听它的。在那之前片选是 0，两片存储器会同时被选中，所以 awake 晚两个沿才来
        /* verilator lint_off PROCASSINIT */
        logic       half = 1'b0;
        logic [1:0] up   = 2'b00;
        /* verilator lint_on PROCASSINIT */
        always_ff @(posedge clk_pix) half <= !half;
        always_ff @(posedge clk)     up   <= {up[0], 1'b1};
        assign clk     = half;
        assign awake   = up[1];
        assign done_oe = 1'b0;
        por #(.BITS(6)) u_por_pix (.clk(clk_pix), .locked(1'b1), .rst_btn(1'b0), .rst(rst_pix));
        por #(.BITS(6)) u_por     (.clk(clk),     .locked(1'b1), .rst_btn(reboot), .rst(rst));
        logic unused_f;
        assign unused_f = &{1'b0, rst_n_i, started};
    end

    // ───────────────────────── 整个系统 ─────────────────────────
    logic [3:0] qspi_oe;
    logic [5:0] ext_oe;
    logic [2:0] led;
    logic       tx;
    g1_soc #(
        .CHIP(CHIP), .ROM_INIT(ROM_INIT), .FONT(FONT), .KEYS(KEYS),
        .IC_BYTES(IC_BYTES), .DC_BYTES(DC_BYTES), .WAYS(WAYS), .LINE_BYTES(LINE_BYTES), .BTB(BTB), .PHT(PHT)
    ) u_soc (
        .clk, .rst, .clk_pix, .rst_pix, .started, .reboot,
        .btn(~{btn_a_n_i, btn_right_n_i, btn_left_n_i, btn_down_n_i, btn_up_n_i}),
        .uart_rx(uart_rx_i), .uart_tx(tx),
        .qspi_sck(qspi_sck_o), .qspi_cs_n({psram_cs_n_o, flash_cs_n_o}),
        .qspi_o({qspi_io3_o, qspi_io2_o, qspi_io1_o, qspi_io0_o}), .qspi_oe,
        .qspi_i({qspi_io3_i, qspi_io2_i, qspi_io1_i, qspi_io0_i}),
        .sd_cs_n(sd_cs_n_o), .sd_sck(sd_sck_o), .sd_mosi(sd_mosi_o), .sd_miso(sd_miso_i),
        .ps2_clk(ps2_clk_i), .ps2_dat(ps2_dat_i),
        .audio(audio_o),
        .ext_i({ext5_i, ext4_i, ext3_i, ext2_i, ext1_i, ext0_i}),
        .ext_o({ext5_o, ext4_o, ext3_o, ext2_o, ext1_o, ext0_o}), .ext_oe,
        .led,
        .vga_hs(vga_hs_o), .vga_vs(vga_vs_o),
        .vga_r({vga_r1_o, vga_r0_o}), .vga_g({vga_g1_o, vga_g0_o}), .vga_b({vga_b1_o, vga_b0_o})
    );

    assign {qspi_sck_oe, flash_cs_n_oe, psram_cs_n_oe}             = {3{awake}};
    assign {qspi_io3_oe, qspi_io2_oe, qspi_io1_oe, qspi_io0_oe}   = qspi_oe & {4{awake}};
    assign {ext5_oe, ext4_oe, ext3_oe, ext2_oe, ext1_oe, ext0_oe} = ext_oe & {6{awake}};
    assign {led_b_n_oe, led_g_n_oe, led_r_n_oe}                   = led & {3{awake}};
    // 串口线闲着的时候是高的。刚上电，晶振还没有起振，用同步复位的触发器里是乱的；线要是低着，电脑那头就收到一个乱码
    assign uart_tx_o = tx || (CHIP && !awake);
    // PS/2 的两根线我们只听不说：给键盘发命令（比如点亮键盘上的灯）才需要拉它们
    assign {ps2_clk_oe, ps2_dat_oe} = 2'b00;
endmodule
