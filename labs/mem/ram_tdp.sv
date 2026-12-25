// 真双口 RAM：A、B 两个口各自都能读、能写，地址互不相干。
// 每个口在写的周期里输出不变；一个口正在写、另一个口去读同一个单元，读到 x（使用者要保证不依赖它）。
// 这里用 always 而不是 always_ff：语言规定 always_ff 里赋值的变量不许在别的块里再赋值，而 mem 要被两个块写。
module ram_tdp #(
    parameter  int WIDTH = 8,
    parameter  int DEPTH = 1024,
    localparam int AW    = $clog2(DEPTH)
) (
    input  logic             clk,
    input  logic             we_a,
    input  logic [AW-1:0]    addr_a,
    input  logic [WIDTH-1:0] wdata_a,
    output logic [WIDTH-1:0] rdata_a,
    input  logic             we_b,
    input  logic [AW-1:0]    addr_b,
    input  logic [WIDTH-1:0] wdata_b,
    output logic [WIDTH-1:0] rdata_b
);
    logic [WIDTH-1:0] mem [DEPTH];
    logic             same;

    assign same = (addr_a == addr_b);

    always @(posedge clk) begin
        if (we_a) mem[addr_a] <= wdata_a;
        else      rdata_a     <= (we_b && same) ? 'x : mem[addr_a];
    end

    always @(posedge clk) begin
        if (we_b) mem[addr_b] <= wdata_b;
        else      rdata_b     <= (we_a && same) ? 'x : mem[addr_b];
    end
endmodule
