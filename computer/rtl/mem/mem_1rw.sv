// 单口同步 RAM，32 位宽，按字节写。一个周期里要么读、要么写，读出来的数据下个周期出来，不访问的时候一直保持。
// FPGA 上用 UP5K 的四块大 RAM（SB_SPRAM256KA，合起来 128 KiB）；芯片上每一种大小绑一个 SRAM 宏，见 mem/README 一栏的说明。
module mem_1rw #(
    parameter int DEPTH = 32768
) (
    input  logic                     clk,
    input  logic                     en,
    input  logic [3:0]               we,                     // 全 0 是读
    input  logic [$clog2(DEPTH)-1:0] addr,
    input  logic [31:0]              wdata,
    output logic [31:0]              rdata
);
    (* ram_style = "huge" *) logic [31:0] mem [0:DEPTH-1] /* verilator public_flat_rw */;
    always_ff @(posedge clk)
        if (en) begin
            for (int i = 0; i < 4; i++)
                if (we[i]) mem[addr][8*i +: 8] <= wdata[8*i +: 8];
            if (we == 4'd0) rdata <= mem[addr];
        end
endmodule
