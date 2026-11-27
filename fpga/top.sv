// FPGA 上的顶层：SoC 加一个上电复位，端口直接对应开发板的引脚。
module top #(
    parameter     RAM_INIT     = "",           // 上电时 RAM 里的程序
    parameter int RAM_WORDS    = 8192,         // 32 KiB
    parameter int RAM_SYNC     = 1,            // 块 RAM 的接法（见 soc/rtl/ram.sv）
    parameter int CLKS_PER_BIT = 217           // 25 MHz ÷ 115200 波特 ≈ 217 个周期一位
) (
    input  logic       clk,                    // 板上的 25 MHz 晶振
    output logic       uart_txd,               // 接到板上的 USB 转串口芯片
    output logic [7:0] led
);
    // 上电复位：FPGA 加载完配置后，触发器的初值由下面这行决定（都是 0）。
    // 让复位再保持 15 个周期，等时钟稳定下来再放开。
    logic [3:0] por = 4'd0;
    logic       rst;
    always_ff @(posedge clk) begin
        if (por != 4'd15) por <= por + 4'd1;
    end
    assign rst = (por != 4'd15);

    logic halt, retired;                       // 仿真才用的输出，这里不接
    rv_pkg::retire_t ret;

    soc #(
        .RAM_WORDS    (RAM_WORDS),
        .RAM_INIT     (RAM_INIT),
        .RAM_SYNC     (RAM_SYNC != 0),
        .CLKS_PER_BIT (CLKS_PER_BIT)
    ) u_soc (
        .clk, .rst,
        .uart_txd,
        .gpio (led),
        .halt, .retired, .ret
    );
endmodule
