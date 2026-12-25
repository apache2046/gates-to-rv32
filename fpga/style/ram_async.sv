// 64 × 8 的 RAM，异步读。
module ram_async (
    input  logic       clk,
    input  logic       we,
    input  logic [5:0] waddr,
    input  logic [5:0] raddr,
    input  logic [7:0] wdata,
    output logic [7:0] rdata
);
    logic [7:0] mem [64];
    always_ff @(posedge clk) if (we) mem[waddr] <= wdata;
    assign rdata = mem[raddr];
endmodule
