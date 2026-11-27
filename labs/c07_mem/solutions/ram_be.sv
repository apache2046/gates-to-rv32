// 练习 7.1 参考答案
module ram_be #(
    parameter int  DEPTH = 16,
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
            if (wstrb[i]) mem[addr][8*i +: 8] <= wdata[8*i +: 8];    // [起点 +: 宽度]
        end
    end

    assign rdata = mem[addr];
endmodule
