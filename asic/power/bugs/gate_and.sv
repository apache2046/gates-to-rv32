// 直接拿使能和时钟相与。
module tapline (
    input  logic        clk,
    input  logic        en,
    input  logic [15:0] d,
    output logic [15:0] q
);
    logic [15:0] tap [16];
    logic        gclk;

    assign gclk = clk & en;

    always_ff @(posedge gclk) begin
        tap[0] <= d;
        for (int i = 1; i < 16; i++) tap[i] <= tap[i-1];
    end
    assign q = tap[15];
endmodule
