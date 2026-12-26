// 小电脑 G1 的整个系统。同一份源代码，CHIP 选两种变体：
//
//                       CHIP = 0  变体 F，iCE40UP5K             CHIP = 1  变体 C，自己的芯片
//   处理器              core_multi：RV32I，没有中断              core_sys：RV32IMAC，中断、两个 cache、调试
//   0x8000_0000 的内存  128 KiB，片上                            8 MiB，就是 PSRAM，隔着 cache
//   片上另外的 RAM      没有                                     0x4000_0000 起 4 KiB，开机时放栈
//   clk                 clk_pix 的一半，12.5 MHz                 就是 clk_pix，25 MHz
//
// 两种都一样的地址
//   0x0000_1000  启动 ROM，4 KiB        0x0010_0000  关机口      0x0200_0000  CLINT（F 上只有 mtime）
//   0x0c00_0000  PLIC（只有 C 有）      0x1000_0000  UART        0x1001_0000  GPIO：键、灯、扩展口
//   0x1002_0000  SPI：存储卡            0x1003_0000  声音        0x1008_0000  终端的字符内存
//   0x1009_0000  铭牌                   0x2000_0000  flash，16 MiB，只读
//   0x2800_0000  和 flash 原样交换      0x3000_0000  PSRAM，8 MiB，不经过 cache
//
// 终端是另外一台机器：它只和处理器的串口之间有两根线。下面的框图里，虚线两边互相不知道对方是谁。
//
//      UART.tx ───┬──────────────────► 引脚 UART_TX             ┆ 处理器、总线、外设：clk
//                 └─► term ─► VGA                               ┆ 终端、键盘：      clk_pix
//      UART.rx ◄── line_merge ◄─┬───── 引脚 UART_RX
//                               └───── ps2_kbd ◄── 引脚 PS2
module g1_soc #(
    parameter bit CHIP       = 1'b1,
    parameter     ROM_INIT   = "",
    parameter     FONT       = "",
    parameter     KEYS       = "",
    // 只对变体 C 有用，含义见 cpu/sys/rtl/core_sys.sv
    /* verilator lint_off UNUSEDPARAM */
    parameter int IC_BYTES   = 4096,
    parameter int DC_BYTES   = 4096,
    parameter int WAYS       = 2,
    parameter int LINE_BYTES = 32,
    parameter int BTB        = 64,
    parameter int PHT        = 256
    /* verilator lint_on UNUSEDPARAM */
) (
    input  logic       clk,
    input  logic       rst,
    input  logic       clk_pix,
    input  logic       rst_pix,
    output logic       started,              // 启动 ROM 的第一条指令取到了
    output logic       reboot /* verilator public_flat_rd */,     // 软件要求重启
    input  logic [4:0] btn,                  // 上 下 左 右 A，按下是 1
    input  logic       uart_rx,
    output logic       uart_tx,
    output logic       qspi_sck,
    output logic [1:0] qspi_cs_n,            // [0] flash，[1] PSRAM
    output logic [3:0] qspi_o,
    output logic [3:0] qspi_oe,
    input  logic [3:0] qspi_i,
    output logic       sd_cs_n,
    output logic       sd_sck,
    output logic       sd_mosi,
    input  logic       sd_miso,
    input  logic       ps2_clk,
    input  logic       ps2_dat,
    output logic       audio,
    input  logic [5:0] ext_i,
    output logic [5:0] ext_o,
    output logic [5:0] ext_oe,
    output logic [2:0] led,                  // 红 绿 蓝，1 = 亮
    output logic       vga_hs,
    output logic       vga_vs,
    output logic [1:0] vga_r,
    output logic [1:0] vga_g,
    output logic [1:0] vga_b
);
    localparam int CLK_HZ    = CHIP ? 25_000_000 : 12_500_000;
    localparam int RAM_BYTES = CHIP ? 8 * 1024 * 1024 : 128 * 1024;

    // ───────────────────────── 互连 ─────────────────────────
    localparam int NM = CHIP ? 3 : 1, NS = 3;
    localparam logic [NS*32-1:0] S_BASE = {CHIP ? 32'h4000_0000 : 32'h8000_0000, 32'h2000_0000, 32'h0000_0000};
    localparam logic [NS*32-1:0] S_MASK = {CHIP ? 32'hffff_f000 : ~(32'(RAM_BYTES) - 32'd1), 32'he000_0000, 32'he000_0000};
    logic [NM-1:0][mbus_pkg::REQ_W-1:0] m_req;
    logic [NM-1:0][mbus_pkg::RSP_W-1:0] m_rsp;
    mbus_pkg::req_t apb_req, mem_req, ram_req;
    mbus_pkg::rsp_t apb_rsp, mem_rsp, ram_rsp;
    logic           sys_rst;                                 // 变体 C 上，调试器也可以复位系统
    mbus_xbar #(.NM(NM), .NS(NS), .BASE(S_BASE), .MASK(S_MASK)) u_xbar (
        .clk, .rst(sys_rst), .m_req, .m_rsp, .s_req({ram_req, mem_req, apb_req}), .s_rsp({ram_rsp, mem_rsp, apb_rsp})
    );
    mbus_sram #(.WORDS(CHIP ? 1024 : RAM_BYTES / 4)) u_ram (.clk, .rst(sys_rst), .req(ram_req), .rsp(ram_rsp));
    qspi_mem u_qspi (
        .clk, .rst(sys_rst), .req(mem_req), .rsp(mem_rsp),
        .sck(qspi_sck), .cs_n(qspi_cs_n), .io_o(qspi_o), .io_oe(qspi_oe), .io_i(qspi_i)
    );

    localparam int P_FINISHER = 0, P_TIME = 1, P_UART = 2, P_GPIO = 3, P_SPI = 4,
                   P_SOUND = 5, P_TERM = 6, P_ID = 7, P_ROM = 8, P_PLIC = 9, NP = 10;
    localparam logic [NP*32-1:0] P_BASE = {
        CHIP ? 32'h0c00_0000 : 32'd1,                        // 9 PLIC
        32'h0000_1000,                                       // 8 启动 ROM
        32'h1009_0000,                                       // 7 铭牌
        32'h1008_0000,                                       // 6 终端
        32'h1003_0000,                                       // 5 声音
        32'h1002_0000,                                       // 4 SPI
        32'h1001_0000,                                       // 3 GPIO
        32'h1000_0000,                                       // 2 UART
        32'h0200_0000,                                       // 1 CLINT
        32'h0010_0000                                        // 0 关机口
    };
    localparam logic [NP*32-1:0] P_MASK = {
        CHIP ? 32'hffc0_0000 : 32'd0, 32'hffff_f000, 32'hffff_f000, 32'hffff_e000,
        32'hffff_f000, 32'hffff_f000, 32'hffff_f000, 32'hffff_f000, 32'hffff_0000, 32'hffff_f000
    };
    logic [NP-1:0]       psel, pready, pslverr;
    logic                penable, pwrite;
    logic [31:0]         paddr, pwdata;
    logic [3:0]          pstrb;
    logic [NP-1:0][31:0] prdata;
    mbus_apb #(.NP(NP), .BASE(P_BASE), .MASK(P_MASK)) u_bridge (
        .clk, .rst(sys_rst), .req(apb_req), .rsp(apb_rsp),
        .psel, .penable, .pwrite, .paddr, .pwdata, .pstrb, .prdata, .pready, .pslverr
    );

    // ───────────────────────── 两种变体不一样的部分 ─────────────────────────
    logic        retired /* verilator public_flat_rd */;     // 做完了一条指令：给测试台数
    logic [31:0] gpio_out;
    logic        irq_uart, irq_gpio, irq_spi;
    logic        tdo, tdo_en;                                // 变体 C：JTAG 占着扩展口的头四根
    if (CHIP) begin : g_c
        logic              ndmreset, irq_software, irq_timer, irq_external, irq_sound;
        logic              dbg_haltreq, dbg_resumereq, dbg_halted;
        logic              dbg_cmd_valid, dbg_cmd_ready, dbg_rsp_valid, dbg_rsp_err;
        logic [31:0]       dbg_rsp_data, i_addr, d_addr, irq_src;
        logic [63:0]       mtime;
        sys_pkg::dbg_cmd_t dbg_cmd;
        sys_pkg::perf_t    perf;
        sys_pkg::retire_t  ret;
        mbus_pkg::req_t    i_req, d_req, j_req, j_req_raw;
        mbus_pkg::rsp_t    i_rsp, d_rsp, j_rsp;
        assign sys_rst = rst || ndmreset;

        core_sys #(
            .RESET_PC(32'h0000_1000), .BTB_ENTRIES(BTB), .PHT_ENTRIES(PHT),
            .IC_BYTES(IC_BYTES), .IC_WAYS(WAYS), .IC_LINE_BYTES(LINE_BYTES),
            .DC_BYTES(DC_BYTES), .DC_WAYS(WAYS), .DC_LINE_BYTES(LINE_BYTES), .DEBUG(1'b1)
        ) u_core (
            .clk, .rst(sys_rst),
            .ibus_a_valid(i_req.a_valid), .ibus_a_ready(i_rsp.a_ready), .ibus_a_addr(i_addr), .ibus_a_len(i_req.a_len),
            .ibus_r_valid(i_rsp.r_valid), .ibus_r_ready(i_req.r_ready), .ibus_r_data(i_rsp.r_data),
            .ibus_r_err(i_rsp.r_err), .ibus_r_last(i_rsp.r_last),
            .dbus_a_valid(d_req.a_valid), .dbus_a_ready(d_rsp.a_ready), .dbus_a_addr(d_addr),
            .dbus_a_write(d_req.a_write), .dbus_a_len(d_req.a_len),
            .dbus_w_valid(d_req.w_valid), .dbus_w_ready(d_rsp.w_ready), .dbus_w_data(d_req.w_data),
            .dbus_w_strb(d_req.w_strb), .dbus_w_last(d_req.w_last),
            .dbus_r_valid(d_rsp.r_valid), .dbus_r_ready(d_req.r_ready), .dbus_r_data(d_rsp.r_data),
            .dbus_r_err(d_rsp.r_err), .dbus_r_last(d_rsp.r_last),
            .irq_software, .irq_timer, .irq_external, .mtime,
            .dbg_haltreq, .dbg_resumereq, .dbg_halted, .dbg_cmd_valid, .dbg_cmd_ready, .dbg_cmd,
            .dbg_rsp_valid, .dbg_rsp_data, .dbg_rsp_err,
            .perf, .ret
        );
        assign {i_req.a_write, i_req.w_valid, i_req.w_data, i_req.w_strb, i_req.w_last} = '0;                // 取指口只读
        // 0x8000_0000 起的 8 MiB 就是 PSRAM。在进 crossbar 之前把地址换成 0x3000_0000，那里就只要一个从设备口
        assign i_req.a_addr = {(i_addr[31:23] == 9'h100) ? 9'h060 : i_addr[31:23], i_addr[22:0]};
        assign d_req.a_addr = {(d_addr[31:23] == 9'h100) ? 9'h060 : d_addr[31:23], d_addr[22:0]};
        always_comb begin
            j_req        = j_req_raw;
            j_req.a_addr = {(j_req_raw.a_addr[31:23] == 9'h100) ? 9'h060 : j_req_raw.a_addr[31:23], j_req_raw.a_addr[22:0]};
        end
        assign m_req = {j_req, d_req, i_req};
        assign {j_rsp, d_rsp, i_rsp} = m_rsp;
        assign started = i_rsp.r_valid;
        assign retired = ret.valid;

        clint #(.TICK(2)) u_time (                           // 25 MHz ÷ 2：mtime 走得和变体 F 一样快
            .clk, .rst(sys_rst), .psel(psel[P_TIME]), .penable, .pwrite, .paddr, .pwdata, .pstrb,
            .prdata(prdata[P_TIME]), .pready(pready[P_TIME]), .pslverr(pslverr[P_TIME]), .mtime, .irq_software, .irq_timer
        );
        always_comb begin                                    // 编号和 soc/ 里的一样
            irq_src     = 32'd0;
            irq_src[1]  = irq_gpio;
            irq_src[2]  = irq_spi;
            irq_src[6]  = irq_sound;
            irq_src[10] = irq_uart;
        end
        plic #(.N(32)) u_plic (
            .clk, .rst(sys_rst), .psel(psel[P_PLIC]), .penable, .pwrite, .paddr, .pwdata, .pstrb,
            .prdata(prdata[P_PLIC]), .pready(pready[P_PLIC]), .pslverr(pslverr[P_PLIC]), .src(irq_src), .irq(irq_external)
        );
        logic [3:0] pwm_out;
        pwm u_sound (
            .clk, .rst(sys_rst), .psel(psel[P_SOUND]), .penable, .pwrite, .paddr, .pwdata, .pstrb,
            .prdata(prdata[P_SOUND]), .pready(pready[P_SOUND]), .pslverr(pslverr[P_SOUND]), .pwm_out, .irq(irq_sound)
        );
        assign audio  = pwm_out[0];
        assign tdo_en = !gpio_out[31];
        jtag_debug u_debug (                                 // 只有上电复位管它：系统复位的时候，调试器还要能说话
            .clk, .rst, .ndmreset, .tck(ext_i[0] && tdo_en), .tms(ext_i[1]), .tdi(ext_i[2]), .tdo,
            .m_req(j_req_raw), .m_rsp(j_rsp), .dbg_haltreq, .dbg_resumereq, .dbg_halted,
            .dbg_cmd_valid, .dbg_cmd_ready, .dbg_cmd, .dbg_rsp_valid, .dbg_rsp_data, .dbg_rsp_err
        );
        logic unused_c;
        assign unused_c = &{1'b0, i_rsp.w_ready, perf, ret, pwm_out[3:1]};
    end else begin : g_f
        logic            mem_valid, mem_ready, halt, illegal;
        logic [31:0]     mem_addr, mem_wdata, mem_rdata;
        logic [3:0]      mem_wstrb;
        rv_pkg::retire_t ret;
        mbus_pkg::req_t  d_req;
        mbus_pkg::rsp_t  d_rsp;
        assign sys_rst = rst;
        core_multi #(.RESET_PC(32'h0000_1000)) u_core (
            .clk, .rst, .mem_valid, .mem_ready, .mem_addr, .mem_wdata, .mem_wstrb, .mem_rdata, .halt, .illegal, .ret
        );
        // core_multi 给出的地址总是对齐到字，要哪几个字节由 mem_wstrb 说。内存这样就够了，串口却不够：它的寄存器一个占一个字节，
        // 要看地址的低两位才知道碰的是哪一个（写 FCR 打开 FIFO，就是在字的中间写一个字节）。完整的地址在退休口上有
        mem2mbus u_adapt (
            .clk, .rst, .mem_valid, .mem_ready, .mem_addr({mem_addr[31:2], ret.mem_addr[1:0]}), .mem_wdata, .mem_wstrb, .mem_rdata,
            .a_valid(d_req.a_valid), .a_ready(d_rsp.a_ready), .a_addr(d_req.a_addr), .a_write(d_req.a_write), .a_len(d_req.a_len),
            .w_valid(d_req.w_valid), .w_ready(d_rsp.w_ready), .w_data(d_req.w_data), .w_strb(d_req.w_strb), .w_last(d_req.w_last),
            .r_valid(d_rsp.r_valid), .r_ready(d_req.r_ready), .r_data(d_rsp.r_data)
        );
        assign m_req   = d_req;
        assign d_rsp   = m_rsp;
        assign started = mem_ready;
        assign retired = ret.valid;

        mtime u_time (
            .clk, .rst, .psel(psel[P_TIME]), .penable, .pwrite, .paddr,
            .prdata(prdata[P_TIME]), .pready(pready[P_TIME]), .pslverr(pslverr[P_TIME])
        );
        sound u_sound (
            .clk, .rst, .psel(psel[P_SOUND]), .penable, .pwrite, .paddr, .pwdata, .pstrb,
            .prdata(prdata[P_SOUND]), .pready(pready[P_SOUND]), .pslverr(pslverr[P_SOUND]), .out(audio)
        );
        assign {prdata[P_PLIC], pready[P_PLIC], pslverr[P_PLIC], tdo, tdo_en} = '0;
        logic unused_f;
        assign unused_f = &{1'b0, d_rsp.r_err, d_rsp.r_last, halt, illegal, ret, mem_addr[1:0], psel[P_PLIC],
                            irq_uart, irq_gpio, irq_spi};
    end

    // ───────────────────────── 两种变体都有的外设 ─────────────────────────
    logic        halt /* verilator public_flat_rd */;        // 程序说“可以关机了”。真机上没有人听，仿真时测试台听
    logic [15:0] halt_code;
    logic        soc_rx;                                     // 合并以后的串口线
    finisher u_finisher (
        .clk, .rst(sys_rst), .psel(psel[P_FINISHER]), .penable, .pwrite, .paddr, .pwdata, .pstrb,
        .prdata(prdata[P_FINISHER]), .pready(pready[P_FINISHER]), .pslverr(pslverr[P_FINISHER]), .halt, .code(halt_code), .reboot
    );
    uart16550 #(.DIV_RESET(CHIP ? 16'd40 : 16'd20)) u_uart (            // 39 062 波特，和 38 400 差 1.7%
        .clk, .rst(sys_rst), .psel(psel[P_UART]), .penable, .pwrite, .paddr, .pwdata, .pstrb,
        .prdata(prdata[P_UART]), .pready(pready[P_UART]), .pslverr(pslverr[P_UART]), .rx(soc_rx), .tx(uart_tx), .irq(irq_uart)
    );
    // GPIO 的输出：[2:0] 灯  [13:8] 扩展口送什么  [21:16] 扩展口哪几根在送  [31] 变体 C：不要 JTAG，把那四根还给扩展口
    // 输入：[4:0] 键  [13:8] 扩展口。没有用到的位写不进去，也就不占触发器
    localparam logic [31:0] G_MASK = CHIP ? 32'h803f_3f1f : 32'h003f_3f1f;
    gpio u_gpio (
        .clk, .rst(sys_rst), .psel(psel[P_GPIO]), .penable, .pwrite, .paddr, .pwdata(pwdata & G_MASK), .pstrb,
        .prdata(prdata[P_GPIO]), .pready(pready[P_GPIO]), .pslverr(pslverr[P_GPIO]),
        .pins_in({18'd0, ext_i, 3'd0, btn}), .pins_out(gpio_out), .irq(irq_gpio)
    );
    assign led    = gpio_out[2:0];
    assign ext_o  = tdo_en ? {gpio_out[13:12], tdo, 3'b000} : gpio_out[13:8];
    assign ext_oe = tdo_en ? {gpio_out[21:20], 4'b1000}     : gpio_out[21:16];

    logic           sd_other;                                // SPI 的 1 号片选没有接东西
    mbus_pkg::rsp_t no_window;
    spi u_spi (
        .clk, .rst(sys_rst), .psel(psel[P_SPI]), .penable, .pwrite, .paddr, .pwdata, .pstrb,
        .prdata(prdata[P_SPI]), .pready(pready[P_SPI]), .pslverr(pslverr[P_SPI]), .win_req('0), .win_rsp(no_window),
        .sck(sd_sck), .mosi(sd_mosi), .miso(sd_miso), .cs_n({sd_other, sd_cs_n}), .irq(irq_spi)
    );
    g1_id #(.CHIP(CHIP), .CLK_HZ(CLK_HZ), .RAM_BYTES(RAM_BYTES), .STACK(CHIP ? 32'h4000_1000 : 32'h8002_0000)) u_id (
        .psel(psel[P_ID]), .penable, .pwrite, .paddr,
        .prdata(prdata[P_ID]), .pready(pready[P_ID]), .pslverr(pslverr[P_ID])
    );
    bootrom #(.INIT(ROM_INIT)) u_rom (
        .clk, .rst(sys_rst), .psel(psel[P_ROM]), .penable, .pwrite, .paddr, .pwdata, .pstrb,
        .prdata(prdata[P_ROM]), .pready(pready[P_ROM]), .pslverr(pslverr[P_ROM])
    );

    // ───────────────────────── 终端 ─────────────────────────
    logic       tick, ask, kbd_valid, kbd_ready, say_valid, say_ready, kbd_bad;
    logic [7:0] row, col, kbd_data, say_data;
    term #(.FONT(FONT)) u_term (
        .clk(clk_pix), .rst(rst_pix), .line(uart_tx), .tick, .ask, .row, .col,
        .hs(vga_hs), .vs(vga_vs), .r(vga_r), .g(vga_g), .b(vga_b),
        .pclk(clk), .prst(sys_rst), .psel(psel[P_TERM]), .penable, .pwrite, .paddr, .pwdata, .pstrb,
        .prdata(prdata[P_TERM]), .pready(pready[P_TERM]), .pslverr(pslverr[P_TERM])
    );
    ps2_kbd #(.KEYS(KEYS)) u_kbd (
        .clk(clk_pix), .rst(rst_pix), .ps2_clk, .ps2_dat,
        .valid(kbd_valid), .data(kbd_data), .ready(kbd_ready), .bad(kbd_bad)
    );
    cursor_reply u_reply (
        .clk(clk_pix), .rst(rst_pix), .ask, .row, .col, .kbd_valid, .kbd_data, .kbd_ready,
        .valid(say_valid), .data(say_data), .ready(say_ready)
    );
    line_merge u_merge (
        .clk(clk_pix), .rst(rst_pix), .tick, .line_in(uart_rx), .line_out(soc_rx),
        .valid(say_valid), .data(say_data), .ready(say_ready)
    );

    logic unused;
    assign unused = &{1'b0, gpio_out[31:22], gpio_out[15:14], gpio_out[7:3], halt, halt_code, sd_other, no_window,
                      kbd_bad, retired};
endmodule
