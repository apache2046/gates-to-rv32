// 一个写口、两个读口，两个读地址各走各的。
module ram_2r (
    input  logic        clk,
    input  logic        we,
    input  logic [9:0]  waddr,
    input  logic [9:0]  raddr1,
    input  logic [9:0]  raddr2,
    input  logic [31:0] wdata,
    output logic [31:0] rdata1,
    output logic [31:0] rdata2
);
    (* no_rw_check *) logic [31:0] mem [1024];
    always_ff @(posedge clk) begin
        if (we) mem[waddr] <= wdata;
        rdata1 <= mem[raddr1];
        rdata2 <= mem[raddr2];
    end
endmodule
