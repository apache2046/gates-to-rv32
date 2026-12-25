// 时钟门控单元，IHP SG13G2 版
module icg (
    input  logic clk,
    input  logic en,
    output logic gclk
);
    sg13g2_lgcp_1 u_cell (.CLK (clk), .GATE (en), .GCLK (gclk));
endmodule
