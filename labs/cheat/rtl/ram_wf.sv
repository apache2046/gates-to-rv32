// 单口块 RAM，写优先（write-first）：同一拍写同一地址，读到的是正在写进去的新值
module ram_wf #(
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
        rdata <= we ? wdata : mem[addr];
    end
endmodule
