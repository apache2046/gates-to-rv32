// 存储器不复位；谁用它，谁负责先写后读
module ramrst (
    input  logic       clk,
    input  logic       we,
    input  logic [8:0] addr,
    input  logic [7:0] wdata,
    output logic [7:0] rdata
);
    logic [7:0] mem [512];

    always_ff @(posedge clk) begin
        if (we) mem[addr] <= wdata;
        else    rdata     <= mem[addr];
    end
endmodule
