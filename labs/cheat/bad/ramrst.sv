// 复位时把整块存储器清零
module ramrst_bad (
    input  logic       clk,
    input  logic       rst,
    input  logic       we,
    input  logic [8:0] addr,
    input  logic [7:0] wdata,
    output logic [7:0] rdata
);
    logic [7:0] mem [512];

    always_ff @(posedge clk) begin
        if (rst)
            for (int i = 0; i < 512; i++)
                mem[i] <= '0;
        else if (we)
            mem[addr] <= wdata;
        rdata <= mem[addr];
    end
endmodule
