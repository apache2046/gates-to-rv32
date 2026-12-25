// 单口块 RAM，不变（no-change）：写的那一拍，读出端保持上一次读到的值
module ram_nc #(
    parameter  int DEPTH = 512,
    parameter  int W     = 8,
    localparam int AW    = $clog2(DEPTH)
) (
    input  logic          clk,
    input  logic          we,
    input  logic [AW-1:0] addr,
    input  logic [W-1:0]  wdata,
    output logic [W-1:0]  rdata
);
    logic [W-1:0] mem [DEPTH];

    always_ff @(posedge clk) begin
        if (we) mem[addr] <= wdata;
        else    rdata     <= mem[addr];         // 写和读分在两支里：一拍只做一件
    end
endmodule
