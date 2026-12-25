// 单口同步存储器，用触发器搭：每拍给一个地址，要么写，要么读；读出的数据在下一拍出来。
// 端口和一块真正的 SRAM 硬宏一样，这样才好比面积。
module ram_ff #(
    parameter  int WORDS = 64,
    parameter  int WIDTH = 32,
    localparam int AW    = $clog2(WORDS)
) (
    input  logic             clk,
    input  logic             en,        // 这一拍要访问
    input  logic             we,        // 1 写，0 读
    input  logic [AW-1:0]    addr,
    input  logic [WIDTH-1:0] wdata,
    output logic [WIDTH-1:0] rdata
);
    logic [WIDTH-1:0] mem [WORDS];

    always_ff @(posedge clk) begin
        if (en &&  we) mem[addr] <= wdata;
        if (en && !we) rdata     <= mem[addr];
    end
endmodule
