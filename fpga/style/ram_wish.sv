// 点名要块 RAM，可是读口是异步的：块 RAM 做不到，综合器会停下来，不会悄悄换一种。
module ram_wish (
    input  logic       clk,
    input  logic       we,
    input  logic [5:0] waddr,
    input  logic [5:0] raddr,
    input  logic [7:0] wdata,
    output logic [7:0] rdata
);
    (* ram_style = "block" *) logic [7:0] mem [64];
    always_ff @(posedge clk) if (we) mem[waddr] <= wdata;
    assign rdata = mem[raddr];
endmodule
