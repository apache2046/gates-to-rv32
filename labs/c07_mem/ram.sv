// 单口写、单口读的存储器。写总是同步的；读可以选异步（组合）或同步（打一拍）。
module ram #(
    parameter int WIDTH     = 8,
    parameter int DEPTH     = 16,
    parameter bit SYNC_READ = 1'b0,              // 0：给地址当拍出数据；1：下一拍出数据
    localparam int AW       = $clog2(DEPTH)      // 地址位宽由深度算出，不让使用者填
) (
    input  logic             clk,
    input  logic             we,
    input  logic [AW-1:0]    waddr,
    input  logic [WIDTH-1:0] wdata,
    input  logic [AW-1:0]    raddr,
    output logic [WIDTH-1:0] rdata
);
    logic [WIDTH-1:0] mem [DEPTH];               // DEPTH 个 WIDTH 位的存储单元

    always_ff @(posedge clk) begin
        if (we) mem[waddr] <= wdata;
    end

    if (SYNC_READ) begin : g_sync
        always_ff @(posedge clk) rdata <= mem[raddr];
    end else begin : g_async
        assign rdata = mem[raddr];
    end
endmodule
