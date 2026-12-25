// 写错的时钟门控：没有锁住使能，直接和时钟相与。clk 为高时 en 一跳，gclk 就跟着出毛刺
module icg (
    input  logic clk,
    input  logic en,
    output logic gclk
);
    assign gclk = clk & en;
endmodule
