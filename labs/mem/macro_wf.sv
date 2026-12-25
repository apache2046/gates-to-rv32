// 假想的“买来的”RAM 硬宏：一写一读，同步读，读写撞在同一个单元时给新值（写优先）。
// 练习 rfirst 用它。把它当成一块现成的芯片：可以例化，不可以改。
module macro_wf #(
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

    always_ff @(posedge clk) rdata <= (we && waddr == raddr) ? wdata : mem[raddr];
endmodule
