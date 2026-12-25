// 给读出的寄存器加上异步复位。
module ram_arst (
    input  logic        clk,
    input  logic        arst,
    input  logic        we,
    input  logic [9:0]  waddr,
    input  logic [9:0]  raddr,
    input  logic [31:0] wdata,
    output logic [31:0] rdata
);
    (* no_rw_check *) logic [31:0] mem [1024];
    always_ff @(posedge clk) if (we) mem[waddr] <= wdata;
    always_ff @(posedge clk or posedge arst)
        if (arst) rdata <= 32'd0;
        else      rdata <= mem[raddr];
endmodule
