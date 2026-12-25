// 低 LOW 位每个周期都走；高位只有在低位全是 1（下一个沿要进位）或者复位时才给时钟。
module slowcnt (
    input  logic        clk,
    input  logic        rst,
    output logic [31:0] q
);
    localparam int LOW = 4;

    logic [LOW-1:0]  lo;
    logic [31:LOW]   hi;
    logic            gclk, wrap;

    assign wrap = &lo;
    icg u_icg (.clk (clk), .en (wrap || rst), .gclk (gclk));

    always_ff @(posedge clk)  lo <= rst ? '0 : lo + LOW'(1);
    always_ff @(posedge gclk) hi <= rst ? '0 : hi + (32-LOW)'(1);
    assign q = {hi, lo};
endmodule
