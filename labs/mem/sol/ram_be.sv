// 参考答案：带字节写使能的 RAM
module ram_be #(
    parameter  int DEPTH = 256,
    localparam int AW    = $clog2(DEPTH)
) (
    input  logic          clk,
    input  logic [3:0]    wstrb,
    input  logic [AW-1:0] addr,
    input  logic [31:0]   wdata,
    output logic [31:0]   rdata
);
    logic [31:0] mem [DEPTH];

    always_ff @(posedge clk) begin
        for (int i = 0; i < 4; i++) begin
            if (wstrb[i]) mem[addr][8*i +: 8] <= wdata[8*i +: 8];
        end
        if (wstrb == 4'b0000) rdata <= mem[addr];
    end
endmodule
