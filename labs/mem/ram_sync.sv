// 和 ram_async 只差最后一句：读也放到时钟沿上，数据晚一个周期出来
module ram_sync #(
    parameter  int WIDTH = 8,
    parameter  int DEPTH = 16,
    localparam int AW    = $clog2(DEPTH)
) (
    input  logic             clk,
    input  logic             we,
    input  logic [AW-1:0]    waddr,
    input  logic [WIDTH-1:0] wdata,
    input  logic [AW-1:0]    raddr,
    output logic [WIDTH-1:0] rdata
);
    logic [WIDTH-1:0] mem [DEPTH];

    always_ff @(posedge clk) begin
        if (we) mem[waddr] <= wdata;
    end

    // 读：这个沿看一眼地址，沿之后才给出数据
    always_ff @(posedge clk)
        rdata <= mem[raddr];
endmodule
