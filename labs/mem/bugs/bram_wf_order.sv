// 单口 RAM，想做成写优先：先写，再读，读到的应该就是新值吧
module bram_wf #(
    parameter  int WIDTH = 8,
    parameter  int DEPTH = 512,
    localparam int AW    = $clog2(DEPTH)
) (
    input  logic             clk,
    input  logic             we,
    input  logic [AW-1:0]    addr,
    input  logic [WIDTH-1:0] wdata,
    output logic [WIDTH-1:0] rdata
);
    logic [WIDTH-1:0] mem [DEPTH];

    always_ff @(posedge clk) begin
        if (we) mem[addr] <= wdata;       // 第一步：写进去
        rdata <= mem[addr];               // 第二步：读出来
    end
endmodule
