// 能只写其中几个字节的 RAM。
module ram_be (
    input  logic        clk,
    input  logic [3:0]  strb,
    input  logic [9:0]  waddr,
    input  logic [9:0]  raddr,
    input  logic [31:0] wdata,
    output logic [31:0] rdata
);
    (* no_rw_check *) logic [31:0] mem [1024];
    always_ff @(posedge clk) begin
        for (int i = 0; i < 4; i++)
            if (strb[i]) mem[waddr][8*i +: 8] <= wdata[8*i +: 8];
        rdata <= mem[raddr];
    end
endmodule
