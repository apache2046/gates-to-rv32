// 最简单的存储器：DEPTH 个单元，每个 WIDTH 位；一个写口，一个异步的读口
module ram_async #(
    parameter  int WIDTH = 8,
    parameter  int DEPTH = 16,
    localparam int AW    = $clog2(DEPTH)     // 地址要几位，由深度算出来
) (
    input  logic             clk,
    input  logic             we,
    input  logic [AW-1:0]    waddr,
    input  logic [WIDTH-1:0] wdata,
    input  logic [AW-1:0]    raddr,
    output logic [WIDTH-1:0] rdata
);
    logic [WIDTH-1:0] mem [DEPTH];

    // 写：和普通寄存器一样，只在时钟沿发生
    always_ff @(posedge clk) begin
        if (we) mem[waddr] <= wdata;
    end

    // 读：组合逻辑，地址一变，数据马上跟着变
    assign rdata = mem[raddr];
endmodule
