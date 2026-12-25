// 时钟门控单元，ICsprout55 版。TE 是测试时把时钟强行打开用的，这里接 0
module icg (
    input  logic clk,
    input  logic en,
    output logic gclk
);
    CKGTX1_9TSVT u_cell (.CK (clk), .E (en), .TE (1'b0), .Q (gclk));
endmodule
