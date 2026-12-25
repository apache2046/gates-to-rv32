// 时钟门控单元，sky130 版：端口和 rtl/icg.sv 相同，里面是库里的 dlclkp
module icg (
    input  logic clk,
    input  logic en,
    output logic gclk
);
    sky130_fd_sc_hd__dlclkp_1 u_cell (.CLK (clk), .GATE (en), .GCLK (gclk));
endmodule
