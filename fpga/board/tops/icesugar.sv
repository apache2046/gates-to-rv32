// iCESugar（iCE40UP5K，SG48 封装）。晶振 12 MHz，直接用，不经过 PLL
module icesugar #(
    parameter bit SOC      = 1'b0,                  // 0 = 只装 first；1 = 小系统（多周期处理器，8 KiB 内存，程序在位流里）
    parameter int CLK_HZ   = 12_000_000,
    parameter     RAM_INIT = ""
) (
    input  logic clk,
    input  logic uart_rx,
    output logic uart_tx,
    output logic led_r,                             // 三色灯，低电平点亮
    output logic led_g,
    output logic led_b
);
    if (SOC) begin : g_soc
        logic [7:0] led;
        // 12 MHz 凑不出 115 200（会偏 7%），57 600 只偏 0.2%
        soc_fpga #(.CLK_HZ(CLK_HZ), .BAUD(57_600), .RAM_BYTES(8192), .RAM_INIT(RAM_INIT)) u_soc (
            .clk, .locked(1'b1), .rst_btn(1'b0), .uart_rx, .uart_tx, .btn(8'd0), .led
        );
        assign {led_b, led_g, led_r} = ~led[2:0];
        logic unused;
        assign unused = &{1'b0, led[7:3]};
    end else begin : g_first
        logic rst, on;
        por   u_por (.clk, .locked(1'b1), .rst_btn(1'b0), .rst);
        first #(.CLK_HZ(CLK_HZ)) u_first (.clk, .rst, .uart_tx, .led(on));
        assign {led_b, led_g, led_r} = {1'b1, !on, 1'b1};
        logic unused;
        assign unused = uart_rx;
    end
endmodule
