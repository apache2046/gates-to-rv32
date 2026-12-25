// 故意写错的一份，用来检验测试台
module ram_be #(
    parameter  int WORDS = 256,
    localparam int AW    = $clog2(WORDS)
) (
    input  logic          clk,
    input  logic [3:0]    wstrb,                // 每个字节一位，全 0 就是不写
    input  logic [AW-1:0] waddr,
    input  logic [31:0]   wdata,
    input  logic [AW-1:0] raddr,
    output logic [31:0]   rdata
);
    // no_rw_check 是给 Yosys 的承诺：不会在同一拍读、写同一个地址，不用补旁路电路
    (* no_rw_check *) logic [31:0] mem [WORDS];

    always_ff @(posedge clk) begin
        for (int i = 0; i < 4; i++)
            if (wstrb[i]) mem[waddr][8*i +: 8] <= wdata[7:0];
        rdata <= mem[raddr];
    end
endmodule
