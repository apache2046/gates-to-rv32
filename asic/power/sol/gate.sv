// 256 只触发器共用一个门控单元。使能不再写在 if 里：不该动的时候，时钟沿根本不来。
module tapline (
    input  logic        clk,
    input  logic        en,
    input  logic [15:0] d,
    output logic [15:0] q
);
    logic [15:0] tap [16];
    logic        gclk;

    icg u_icg (.clk (clk), .en (en), .gclk (gclk));

    always_ff @(posedge gclk) begin
        tap[0] <= d;
        for (int i = 1; i < 16; i++) tap[i] <= tap[i-1];
    end
    assign q = tap[15];
endmodule
