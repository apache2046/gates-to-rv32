// 只装 first 的时候，顶层里“整个系统”那一支不会用到，但是综合器要认得这个名字。这里给它一个空壳，省得读进几十个文件
module soc_fpga #(
    parameter int CLK_HZ = 0, BAUD = 0, RAM_BYTES = 0, parameter RAM_INIT = "", ROM_INIT = "", parameter bit BOOT_ROM = 1'b0, HAS_LA = 1'b0
) (
    input  logic       clk, locked, rst_btn, uart_rx,
    output logic       uart_tx,
    input  logic [7:0] btn,
    output logic [7:0] led
);
endmodule
