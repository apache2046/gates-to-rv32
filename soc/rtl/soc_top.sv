// 片上系统的顶层：一颗处理器，一条 mbus crossbar，RAM，一座到 APB 的桥，桥后面一串外设。
//
//        取指  读写数据 │ DMA  显示  加速器  调试          mbus 主设备
//         0      1     │  2    3     4      5
//        ─┴──────┴─────┴──┴────┴─────┴──────┴─  mbus_xbar
//            │                 │            │
//         0 RAM            1 APB 桥      2 flash 窗口      mbus 从设备
//                              │
//          关机口 CLINT PLIC UART GPIO SPI PWM DMA 显示 加速器 逻辑分析仪 启动 ROM
//
// 加一个外设：写一个和 gpio.sv 同样端口的模块，在下面的地址表里加一行，照 u_gpio 例化一次。
module soc_top #(
    // ── 系统 ──
    parameter int          RAM_BYTES     = 128 * 1024,      // 2 的幂
    parameter int          RAM_LATENCY   = 1,               // 第一拍要等几个周期；调大就像接了一片远处的内存
    parameter              RAM_INIT      = "",              // 上电时 RAM 里的内容（$readmemh，每行一个字）
    parameter              ROM_INIT      = "",              // 启动 ROM 的内容，格式相同
    parameter logic [31:0] RESET_PC      = 32'h8000_0000,   // 从启动 ROM 开始：32'h0000_1000
    parameter int          MTIME_TICK    = 1,               // 几个时钟周期 mtime 加 1
    parameter logic [15:0] UART_DIV      = 16'd1,           // 串口复位后的分频系数：时钟 ÷ (16 × 波特率)
    // ── 处理器，含义见 core_sys.sv ──
    parameter bit          M_EXT         = 1'b1,
    parameter bit          A_EXT         = 1'b1,
    parameter bit          C_EXT         = 1'b1,
    parameter bit          U_MODE        = 1'b1,
    parameter int          BPRED         = 3,
    parameter int          BTB_ENTRIES   = 256,
    parameter int          PHT_ENTRIES   = 1024,
    parameter int          IC_BYTES      = 4096,
    parameter int          IC_WAYS       = 2,
    parameter int          IC_LINE_BYTES = 16,
    parameter int          DC_BYTES      = 4096,
    parameter int          DC_WAYS       = 2,
    parameter int          DC_LINE_BYTES = 16,
    parameter bit          DC_WRITEBACK  = 1'b1,
    parameter int          DC_WBUF       = 4,
    parameter bit          FAST_MUL      = 1'b1,
    parameter bit          CUSTOM        = 1'b0,            // 1：opcode custom-0 交给 custom_unit.sv
    // ── 装哪些外设（基本的几个总是在）──
    parameter bit          HAS_SPI       = 1'b0,            // 连同 flash 窗口
    parameter bit          HAS_PWM       = 1'b0,
    parameter bit          HAS_DMA       = 1'b0,
    parameter bit          HAS_VIDEO     = 1'b0,
    parameter int          PIX_DIV       = 2,               // 显示：几个时钟周期一个像素。像素时钟要 25 MHz 左右
    parameter bit          HAS_ACCEL     = 1'b0,
    parameter int          ACCEL_N       = 8,               // 加速器的阵列有 N × N 个乘加单元：4 或 8
    parameter bit          HAS_LA        = 1'b0,
    parameter bit          HAS_ROM       = 1'b0,
    parameter bit          HAS_JTAG      = 1'b0
) (
    input  logic              clk,
    input  logic              rst,                          // 同步，高电平有效
    // UART0
    input  logic              uart_rx,
    output logic              uart_tx,
    // GPIO
    input  logic [31:0]       gpio_in,
    output logic [31:0]       gpio_out,
    // SPI：片选 0 接 flash
    output logic              spi_sck,
    output logic              spi_mosi,
    input  logic              spi_miso,
    output logic [1:0]        spi_cs_n,
    // PWM
    output logic [3:0]        pwm_out,
    // 显示
    output logic              vga_ce,
    output logic              vga_hsync,
    output logic              vga_vsync,
    output logic              vga_de,
    output logic [23:0]       vga_rgb,
    // JTAG
    input  logic              jtag_tck,
    input  logic              jtag_tms,
    input  logic              jtag_tdi,
    output logic              jtag_tdo,
    // 给测试台
    output logic              halt,                         // 程序写了关机口
    output logic [15:0]       halt_code,
    output logic              reboot,
    output sys_pkg::perf_t    perf,
    output sys_pkg::retire_t  ret
);
    // ───────────────────────── 存储映射 ─────────────────────────
    // mbus 从设备。空着的一项写成 BASE = 1、MASK = 0
    localparam int NS = 3;
    localparam logic [NS*32-1:0] S_BASE = {
        HAS_SPI ? 32'h2000_0000 : 32'd1,                    // 2  flash 窗口，256 MiB
        32'h0000_0000,                                      // 1  APB 桥：低 512 MiB
        32'h8000_0000                                       // 0  RAM
    };
    localparam logic [NS*32-1:0] S_MASK = {
        HAS_SPI ? 32'hf000_0000 : 32'd0,
        32'he000_0000,
        ~(32'(RAM_BYTES) - 32'd1)
    };

    // APB 外设。软件这边的同一张表在 sw/lib/soc.h，make check 会核对两边
    localparam int P_FINISHER = 0, P_CLINT = 1, P_PLIC = 2, P_UART = 3, P_GPIO = 4, P_SPI = 5, P_PWM = 6, P_DMA = 7,
                   P_VIDEO = 8, P_ACCEL = 9, P_LA = 10, P_ROM = 11, NP = 12;
    localparam logic [NP*32-1:0] P_BASE /* verilator public_flat_rd */ = {
        HAS_ROM   ? 32'h0000_1000 : 32'd1,                  // 11 启动 ROM
        HAS_LA    ? 32'h1007_0000 : 32'd1,                  // 10 逻辑分析仪
        HAS_ACCEL ? 32'h1006_0000 : 32'd1,                  //  9 加速器
        HAS_VIDEO ? 32'h1005_0000 : 32'd1,                  //  8 显示
        HAS_DMA   ? 32'h1004_0000 : 32'd1,                  //  7 DMA
        HAS_PWM   ? 32'h1003_0000 : 32'd1,                  //  6 PWM
        HAS_SPI   ? 32'h1002_0000 : 32'd1,                  //  5 SPI
        32'h1001_0000,                                      //  4 GPIO
        32'h1000_0000,                                      //  3 UART0
        32'h0c00_0000,                                      //  2 PLIC
        32'h0200_0000,                                      //  1 CLINT
        32'h0010_0000                                       //  0 关机口
    };
    localparam logic [NP*32-1:0] P_MASK /* verilator public_flat_rd */ = {
        HAS_ROM   ? 32'hffff_f000 : 32'd0,
        HAS_LA    ? 32'hffff_f000 : 32'd0,
        HAS_ACCEL ? 32'hffff_f000 : 32'd0,
        HAS_VIDEO ? 32'hffff_f000 : 32'd0,
        HAS_DMA   ? 32'hffff_f000 : 32'd0,
        HAS_PWM   ? 32'hffff_f000 : 32'd0,
        HAS_SPI   ? 32'hffff_f000 : 32'd0,
        32'hffff_f000,
        32'hffff_f000,
        32'hffc0_0000,                                      // 4 MiB
        32'hffff_0000,                                      // 64 KiB
        32'hffff_f000
    };

    // ───────────────────────── 处理器 ─────────────────────────
    logic        ndmreset, sys_rst;
    logic        irq_software, irq_external;
    logic        irq_timer /* verilator public_flat_rd */;       // 这三根线，测试台用来决定波形从哪里开始
    logic [63:0] mtime;
    logic              dbg_haltreq, dbg_resumereq, dbg_halted, dbg_cmd_valid, dbg_cmd_ready, dbg_rsp_valid, dbg_rsp_err;
    logic [31:0]       dbg_rsp_data;
    sys_pkg::dbg_cmd_t dbg_cmd;
    assign sys_rst = rst || ndmreset;                       // 调试器也可以复位整个系统

    mbus_pkg::req_t i_req, d_req, dma_req, vid_req, acc_req, dbg_req;
    mbus_pkg::rsp_t i_rsp /* verilator public_flat_rd */, d_rsp /* verilator public_flat_rd */;       // 测试台数总线上的访问
    mbus_pkg::rsp_t dma_rsp, vid_rsp, acc_rsp, dbg_rsp;

    logic        i_a_valid /* verilator public_flat_rd */, i_r_ready;
    logic [31:0] i_a_addr;
    logic [7:0]  i_a_len;
    logic        d_a_valid /* verilator public_flat_rd */, d_a_write, d_w_valid, d_w_last, d_r_ready;
    logic [31:0] d_a_addr /* verilator public_flat_rd */, d_w_data;
    logic [7:0]  d_a_len;
    logic [3:0]  d_w_strb;
    core_sys #(
        .RESET_PC(RESET_PC), .M_EXT(M_EXT), .A_EXT(A_EXT), .C_EXT(C_EXT), .U_MODE(U_MODE),
        .BPRED(BPRED), .BTB_ENTRIES(BTB_ENTRIES), .PHT_ENTRIES(PHT_ENTRIES),
        .IC_BYTES(IC_BYTES), .IC_WAYS(IC_WAYS), .IC_LINE_BYTES(IC_LINE_BYTES),
        .DC_BYTES(DC_BYTES), .DC_WAYS(DC_WAYS), .DC_LINE_BYTES(DC_LINE_BYTES), .DC_WRITEBACK(DC_WRITEBACK), .DC_WBUF(DC_WBUF),
        .FAST_MUL(FAST_MUL), .CUSTOM(CUSTOM), .DEBUG(HAS_JTAG)
    ) u_core (
        .clk, .rst(sys_rst),
        .ibus_a_valid(i_a_valid), .ibus_a_ready(i_rsp.a_ready), .ibus_a_addr(i_a_addr), .ibus_a_len(i_a_len),
        .ibus_r_valid(i_rsp.r_valid), .ibus_r_ready(i_r_ready), .ibus_r_data(i_rsp.r_data), .ibus_r_err(i_rsp.r_err), .ibus_r_last(i_rsp.r_last),
        .dbus_a_valid(d_a_valid), .dbus_a_ready(d_rsp.a_ready), .dbus_a_addr(d_a_addr), .dbus_a_write(d_a_write), .dbus_a_len(d_a_len),
        .dbus_w_valid(d_w_valid), .dbus_w_ready(d_rsp.w_ready), .dbus_w_data(d_w_data), .dbus_w_strb(d_w_strb), .dbus_w_last(d_w_last),
        .dbus_r_valid(d_rsp.r_valid), .dbus_r_ready(d_r_ready), .dbus_r_data(d_rsp.r_data), .dbus_r_err(d_rsp.r_err), .dbus_r_last(d_rsp.r_last),
        .irq_software, .irq_timer, .irq_external, .mtime,
        .dbg_haltreq, .dbg_resumereq, .dbg_halted, .dbg_cmd_valid, .dbg_cmd_ready, .dbg_cmd, .dbg_rsp_valid, .dbg_rsp_data, .dbg_rsp_err,
        .perf, .ret
    );
    always_comb begin
        i_req         = '0;                                 // 取指口只读
        i_req.a_valid = i_a_valid;
        i_req.a_addr  = i_a_addr;
        i_req.a_len   = i_a_len;
        i_req.r_ready = i_r_ready;
        d_req.a_valid = d_a_valid;
        d_req.a_addr  = d_a_addr;
        d_req.a_write = d_a_write;
        d_req.a_len   = d_a_len;
        d_req.w_valid = d_w_valid;
        d_req.w_data  = d_w_data;
        d_req.w_strb  = d_w_strb;
        d_req.w_last  = d_w_last;
        d_req.r_ready = d_r_ready;
    end
    logic unused_fetch;                                     // 取指口从不写
    assign unused_fetch = i_rsp.w_ready;

    // ───────────────────────── 互连 ─────────────────────────
    // 只有处理器两个口的时候，crossbar 就只有两个主设备口
    localparam bit MORE = HAS_DMA || HAS_VIDEO || HAS_ACCEL || HAS_JTAG;
    mbus_pkg::req_t ram_req, apb_req, win_req;
    mbus_pkg::rsp_t ram_rsp, apb_rsp, win_rsp;
    if (MORE) begin : g_six
        mbus_xbar #(.NM(6), .NS(NS), .BASE(S_BASE), .MASK(S_MASK), .URGENT(6'b001000)) u_xbar (      // 显示控制器优先
            .clk, .rst(sys_rst),
            .m_req({dbg_req, acc_req, vid_req, dma_req, d_req, i_req}), .m_rsp({dbg_rsp, acc_rsp, vid_rsp, dma_rsp, d_rsp, i_rsp}),
            .s_req({win_req, apb_req, ram_req}), .s_rsp({win_rsp, apb_rsp, ram_rsp})
        );
    end else begin : g_two
        mbus_xbar #(.NM(2), .NS(NS), .BASE(S_BASE), .MASK(S_MASK)) u_xbar (
            .clk, .rst(sys_rst),
            .m_req({d_req, i_req}), .m_rsp({d_rsp, i_rsp}), .s_req({win_req, apb_req, ram_req}), .s_rsp({win_rsp, apb_rsp, ram_rsp})
        );
        assign {dbg_rsp, acc_rsp, vid_rsp, dma_rsp} = '0;
        logic unused_more;
        assign unused_more = &{1'b0, dbg_req, acc_req, vid_req, dma_req};
    end

    mbus_ram #(.WORDS(RAM_BYTES / 4), .LATENCY(RAM_LATENCY), .INIT(RAM_INIT)) u_ram (.clk, .rst(sys_rst), .req(ram_req), .rsp(ram_rsp));

    logic [NP-1:0]       psel, pready, pslverr;
    logic                penable, pwrite;
    logic [31:0]         paddr, pwdata;
    logic [3:0]          pstrb;
    logic [NP-1:0][31:0] prdata;
    mbus_apb #(.NP(NP), .BASE(P_BASE), .MASK(P_MASK)) u_bridge (
        .clk, .rst(sys_rst), .req(apb_req), .rsp(apb_rsp), .psel, .penable, .pwrite, .paddr, .pwdata, .pstrb, .prdata, .pready, .pslverr
    );

    // ───────────────────────── 总是在的外设 ─────────────────────────
    logic irq_uart, irq_gpio, irq_spi, irq_pwm, irq_dma, irq_video, irq_accel;
    finisher u_finisher (
        .clk, .rst(sys_rst), .psel(psel[P_FINISHER]), .penable, .pwrite, .paddr, .pwdata, .pstrb,
        .prdata(prdata[P_FINISHER]), .pready(pready[P_FINISHER]), .pslverr(pslverr[P_FINISHER]), .halt, .code(halt_code), .reboot
    );
    clint #(.TICK(MTIME_TICK)) u_clint (
        .clk, .rst(sys_rst), .psel(psel[P_CLINT]), .penable, .pwrite, .paddr, .pwdata, .pstrb,
        .prdata(prdata[P_CLINT]), .pready(pready[P_CLINT]), .pslverr(pslverr[P_CLINT]), .mtime, .irq_software, .irq_timer
    );
    // 中断源的编号，软件那边在 soc.h 里
    logic [31:0] irq_src;
    always_comb begin
        irq_src     = 32'd0;
        irq_src[1]  = irq_gpio;
        irq_src[2]  = irq_spi;
        irq_src[3]  = irq_dma;
        irq_src[4]  = irq_video;
        irq_src[5]  = irq_accel;
        irq_src[6]  = irq_pwm;
        irq_src[10] = irq_uart;
    end
    plic #(.N(32)) u_plic (
        .clk, .rst(sys_rst), .psel(psel[P_PLIC]), .penable, .pwrite, .paddr, .pwdata, .pstrb,
        .prdata(prdata[P_PLIC]), .pready(pready[P_PLIC]), .pslverr(pslverr[P_PLIC]), .src(irq_src), .irq(irq_external)
    );
    uart16550 #(.DIV_RESET(UART_DIV)) u_uart (
        .clk, .rst(sys_rst),
        .psel(psel[P_UART]), .penable, .pwrite, .paddr, .pwdata, .pstrb,
        .prdata(prdata[P_UART]), .pready(pready[P_UART]), .pslverr(pslverr[P_UART]),
        .rx(uart_rx), .tx(uart_tx), .irq(irq_uart)
    );
    gpio u_gpio (
        .clk, .rst(sys_rst), .psel(psel[P_GPIO]), .penable, .pwrite, .paddr, .pwdata, .pstrb,
        .prdata(prdata[P_GPIO]), .pready(pready[P_GPIO]), .pslverr(pslverr[P_GPIO]), .pins_in(gpio_in), .pins_out(gpio_out), .irq(irq_gpio)
    );

    // ───────────────────────── 可以不装的外设 ─────────────────────────
    // 没有装的，地址表里是空项，psel 永远是 0；它的输出在 else 里接成安静的值
    if (HAS_SPI) begin : g_spi
        spi u_spi (
            .clk, .rst(sys_rst), .psel(psel[P_SPI]), .penable, .pwrite, .paddr, .pwdata, .pstrb,
            .prdata(prdata[P_SPI]), .pready(pready[P_SPI]), .pslverr(pslverr[P_SPI]),
            .win_req, .win_rsp, .sck(spi_sck), .mosi(spi_mosi), .miso(spi_miso), .cs_n(spi_cs_n), .irq(irq_spi)
        );
    end else begin : g_no_spi
        assign {prdata[P_SPI], pready[P_SPI], pslverr[P_SPI], irq_spi} = '0;
        assign {spi_sck, spi_mosi, spi_cs_n} = 4'b0011;
        assign win_rsp = '0;
        logic unused_spi;
        assign unused_spi = &{1'b0, spi_miso, win_req, psel[P_SPI]};
    end

    if (HAS_PWM) begin : g_pwm
        pwm u_pwm (
            .clk, .rst(sys_rst), .psel(psel[P_PWM]), .penable, .pwrite, .paddr, .pwdata, .pstrb,
            .prdata(prdata[P_PWM]), .pready(pready[P_PWM]), .pslverr(pslverr[P_PWM]), .pwm_out, .irq(irq_pwm)
        );
    end else begin : g_no_pwm
        assign {prdata[P_PWM], pready[P_PWM], pslverr[P_PWM], irq_pwm, pwm_out} = '0;
        logic unused_pwm;
        assign unused_pwm = psel[P_PWM];
    end

    if (HAS_DMA) begin : g_dma
        dma u_dma (
            .clk, .rst(sys_rst), .psel(psel[P_DMA]), .penable, .pwrite, .paddr, .pwdata, .pstrb,
            .prdata(prdata[P_DMA]), .pready(pready[P_DMA]), .pslverr(pslverr[P_DMA]), .m_req(dma_req), .m_rsp(dma_rsp), .irq(irq_dma)
        );
    end else begin : g_no_dma
        assign {prdata[P_DMA], pready[P_DMA], pslverr[P_DMA], irq_dma, dma_req} = '0;
        logic unused_dma;
        assign unused_dma = &{1'b0, psel[P_DMA], dma_rsp};
    end

    if (HAS_VIDEO) begin : g_video
        video #(.PIX_DIV(PIX_DIV)) u_video (
            .clk, .rst(sys_rst), .psel(psel[P_VIDEO]), .penable, .pwrite, .paddr, .pwdata, .pstrb,
            .prdata(prdata[P_VIDEO]), .pready(pready[P_VIDEO]), .pslverr(pslverr[P_VIDEO]), .m_req(vid_req), .m_rsp(vid_rsp),
            .pix_ce(vga_ce), .hsync(vga_hsync), .vsync(vga_vsync), .de(vga_de), .rgb(vga_rgb), .irq(irq_video)
        );
    end else begin : g_no_video
        assign {prdata[P_VIDEO], pready[P_VIDEO], pslverr[P_VIDEO], irq_video, vid_req} = '0;
        assign {vga_ce, vga_hsync, vga_vsync, vga_de, vga_rgb} = {4'b0110, 24'd0};
        logic unused_video;
        assign unused_video = &{1'b0, psel[P_VIDEO], vid_rsp};
    end

    if (HAS_ACCEL) begin : g_accel
        accel #(.N(ACCEL_N)) u_accel (
            .clk, .rst(sys_rst), .psel(psel[P_ACCEL]), .penable, .pwrite, .paddr, .pwdata, .pstrb,
            .prdata(prdata[P_ACCEL]), .pready(pready[P_ACCEL]), .pslverr(pslverr[P_ACCEL]), .m_req(acc_req), .m_rsp(acc_rsp), .irq(irq_accel)
        );
    end else begin : g_no_accel
        assign {prdata[P_ACCEL], pready[P_ACCEL], pslverr[P_ACCEL], irq_accel, acc_req} = '0;
        logic unused_accel;
        assign unused_accel = &{1'b0, psel[P_ACCEL], acc_rsp};
    end

    if (HAS_LA) begin : g_la
        logic [31:0] probe;                                 // 想看什么就接什么
        assign probe = {irq_external, irq_timer, uart_rx, uart_tx, i_req.a_valid, i_rsp.a_ready, i_rsp.r_valid, d_req.a_valid,
                        d_rsp.a_ready, d_rsp.r_valid, d_req.a_write, ret.trap, ret.valid, ret.pc[18:0]};
        logic_analyser u_la (
            .clk, .rst(sys_rst), .psel(psel[P_LA]), .penable, .pwrite, .paddr, .pwdata, .pstrb,
            .prdata(prdata[P_LA]), .pready(pready[P_LA]), .pslverr(pslverr[P_LA]), .probe
        );
    end else begin : g_no_la
        assign {prdata[P_LA], pready[P_LA], pslverr[P_LA]} = '0;
        logic unused_la;
        assign unused_la = psel[P_LA];
    end

    if (HAS_ROM) begin : g_rom
        bootrom #(.INIT(ROM_INIT)) u_rom (
            .clk, .rst(sys_rst), .psel(psel[P_ROM]), .penable, .pwrite, .paddr, .pwdata, .pstrb,
            .prdata(prdata[P_ROM]), .pready(pready[P_ROM]), .pslverr(pslverr[P_ROM])
        );
    end else begin : g_no_rom
        assign {prdata[P_ROM], pready[P_ROM], pslverr[P_ROM]} = '0;
        logic unused_rom;
        assign unused_rom = psel[P_ROM];
    end

    if (HAS_JTAG) begin : g_jtag
        jtag_debug u_debug (
            .clk, .rst, .ndmreset, .tck(jtag_tck), .tms(jtag_tms), .tdi(jtag_tdi), .tdo(jtag_tdo), .m_req(dbg_req), .m_rsp(dbg_rsp),
            .dbg_haltreq, .dbg_resumereq, .dbg_halted, .dbg_cmd_valid, .dbg_cmd_ready, .dbg_cmd, .dbg_rsp_valid, .dbg_rsp_data, .dbg_rsp_err
        );
    end else begin : g_no_jtag
        assign {ndmreset, jtag_tdo, dbg_haltreq, dbg_resumereq, dbg_cmd_valid, dbg_cmd, dbg_req} = '0;
        logic unused_jtag;
        assign unused_jtag = &{1'b0, jtag_tck, jtag_tms, jtag_tdi, dbg_halted, dbg_cmd_ready, dbg_rsp_valid, dbg_rsp_data, dbg_rsp_err, dbg_rsp};
    end
endmodule
