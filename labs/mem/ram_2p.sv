// 一写一读的块 RAM 模板。读写撞在同一个单元时读出 x：
// 仿真里一旦有人依赖了这种情形，x 会立刻暴露出来；综合器则知道这时给什么都行，不必再加保护电路。
module ram_2p #(
    parameter  int WIDTH = 8,
    parameter  int DEPTH = 256,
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

    always_ff @(posedge clk) rdata <= (we && waddr == raddr) ? 'x : mem[raddr];
endmodule
