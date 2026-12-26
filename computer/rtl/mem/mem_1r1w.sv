// 同步 RAM：一个写口，一个读口，地址在时钟沿送进去，数据下个周期出来。FPGA 上它变成块 RAM。
// 同一个周期又写又读同一个地址，读出来的东西作废：真的存储器就是这样，用它的人要躲开（或者不在乎）。
module mem_1r1w #(
    parameter int DEPTH = 2048,
    parameter int WIDTH = 16
) (
    input  logic                     clk,
    input  logic                     we,
    input  logic [$clog2(DEPTH)-1:0] waddr,
    input  logic [WIDTH-1:0]         wdata,
    input  logic [$clog2(DEPTH)-1:0] raddr,
    output logic [WIDTH-1:0]         rdata
);
    // no_rw_check：告诉 Yosys 不必为“同时读写同一个地址”补电路
    (* no_rw_check *) logic [WIDTH-1:0] mem [0:DEPTH-1];
    always_ff @(posedge clk) begin
        if (we) mem[waddr] <= wdata;
        rdata <= mem[raddr];
    end
endmodule
