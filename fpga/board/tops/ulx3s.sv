// ULX3S（ECP5，CABGA381 封装）。晶振 25 MHz，PLL 变成 40 MHz
module ulx3s #(
    parameter bit SOC      = 1'b0,                  // 0 = 只装 first；1 = 整个系统，从启动 ROM 开始，等串口送程序
    parameter int CLK_HZ   = 40_000_000,
    parameter     ROM_INIT = ""
) (
    input  logic       clk_25mhz,
    input  logic       ftdi_txd,                    // 名字是 USB 芯片那一头的：它的发送，就是这里的接收
    output logic       ftdi_rxd,
    input  logic [1:0] btn,                         // btn[0] 平时是 1，按下是 0；btn[1] 正好相反
    output logic [7:0] led,
    output logic       wifi_gpio0                   // 要一直送 1，否则板上的 ESP32 会把 FPGA 的配置改掉
);
    logic clk, locked;
    pll_40 u_pll (.clkin(clk_25mhz), .clkout0(clk), .locked);       // build/pll_40.v，由 ecppll 生成
    assign wifi_gpio0 = 1'b1;

    if (SOC) begin : g_soc
        soc_fpga #(.CLK_HZ(CLK_HZ), .RAM_BYTES(65536), .BOOT_ROM(1'b1), .ROM_INIT(ROM_INIT), .HAS_LA(1'b1)) u_soc (
            .clk, .locked, .rst_btn(!btn[0]), .uart_rx(ftdi_txd), .uart_tx(ftdi_rxd), .btn({7'd0, btn[1]}), .led
        );
    end else begin : g_first
        logic rst, on;
        por   u_por (.clk, .locked, .rst_btn(!btn[0]), .rst);
        first #(.CLK_HZ(CLK_HZ)) u_first (.clk, .rst, .uart_tx(ftdi_rxd), .led(on));
        assign led = {locked, 5'd0, btn[1], on};
        logic unused;
        assign unused = ftdi_txd;
    end
endmodule
