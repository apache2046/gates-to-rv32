// 各种板子共用的一层：里面是整个 SoC，外面只剩板子上真的有的几样东西。每块板子自己的顶层只管引脚和 PLL。
// 上电以后由谁来复位、按键怎样接进来，都在这里。
module soc_fpga #(
    parameter int          CLK_HZ       = 48_000_000,
    parameter int          BAUD         = 115_200,
    // 下面的原样交给 soc_top，含义见那里
    parameter int          RAM_BYTES    = 64 * 1024,
    parameter              RAM_INIT     = "",
    parameter              ROM_INIT     = "",
    parameter bit          BOOT_ROM     = 1'b0,             // 1 = 从启动 ROM 里的串口引导程序开始执行
    parameter bit          HAS_LA       = 1'b0,
    parameter bit          C_EXT        = 1'b1,
    parameter int          BPRED        = 3,
    parameter int          BTB_ENTRIES  = 256,
    parameter int          PHT_ENTRIES  = 1024,
    parameter int          IC_BYTES     = 4096,
    parameter int          IC_WAYS      = 2,
    parameter int          DC_BYTES     = 4096,
    parameter int          DC_WAYS      = 2,
    parameter bit          DC_WRITEBACK = 1'b1,
    parameter bit          FAST_MUL     = 1'b1
) (
    input  logic       clk,
    input  logic       locked,                              // PLL 已经锁定；没有用 PLL 就接 1
    input  logic       rst_btn,                             // 复位键，按下为 1（和时钟无关，这里会同步）
    input  logic       uart_rx,
    output logic       uart_tx,
    input  logic [7:0] btn,                                 // 其余的键，按下为 1
    output logic [7:0] led
);
    // 串口的分频系数是整数，除不尽就四舍五入，实际的波特率会偏一点。偏得太多，两头的字就对不上。
    // 仿真发现不了：那里收发两头用的是同一个时钟。所以在这里算好，偏过 2% 就不让综合通过
    localparam int DIV   = (CLK_HZ + 8 * BAUD) / (16 * BAUD);
    localparam int REAL  = (DIV == 0) ? 0 : CLK_HZ / (16 * DIV);
    localparam int ERROR = (REAL > BAUD) ? REAL - BAUD : BAUD - REAL;
    if (ERROR > BAUD / 50) begin : g_baud
        $error("BAUD: this clock cannot make this baud rate within 2 percent");
    end

    logic rst;
    por u_por (.clk, .locked, .rst_btn, .rst);

    logic [31:0] gpio_out;
    assign led = gpio_out[7:0];

    // 仿真用的那些输出（退休记录、性能计数）不接：没有人看的逻辑，综合时会整块删掉
    /* verilator lint_off PINCONNECTEMPTY */
    soc_top #(
        .RAM_BYTES(RAM_BYTES), .RAM_INIT(RAM_INIT), .ROM_INIT(ROM_INIT), .HAS_ROM(BOOT_ROM), .RESET_PC(BOOT_ROM ? 32'h0000_1000 : 32'h8000_0000),
        .UART_DIV(16'(DIV)), .HAS_LA(HAS_LA), .C_EXT(C_EXT), .BPRED(BPRED), .BTB_ENTRIES(BTB_ENTRIES), .PHT_ENTRIES(PHT_ENTRIES),
        .IC_BYTES(IC_BYTES), .IC_WAYS(IC_WAYS), .DC_BYTES(DC_BYTES), .DC_WAYS(DC_WAYS), .DC_WRITEBACK(DC_WRITEBACK), .FAST_MUL(FAST_MUL)
    ) u_soc (
        .clk, .rst, .uart_rx, .uart_tx,
        .gpio_in({24'd0, btn}), .gpio_out(gpio_out),        // GPIO 里自带两级同步器
        .spi_sck(), .spi_mosi(), .spi_miso(1'b0), .spi_cs_n(), .pwm_out(),
        .vga_ce(), .vga_hsync(), .vga_vsync(), .vga_de(), .vga_rgb(),
        .jtag_tck(1'b0), .jtag_tms(1'b0), .jtag_tdi(1'b0), .jtag_tdo(),
        .halt(), .halt_code(), .reboot(), .perf(), .ret()
    );
    /* verilator lint_on PINCONNECTEMPTY */

    logic unused;
    assign unused = &{1'b0, gpio_out[31:8]};
endmodule
