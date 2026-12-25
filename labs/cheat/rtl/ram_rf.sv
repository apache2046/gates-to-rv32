// 单口块 RAM，读优先（read-first）：同一拍写同一地址，读到的是写之前的旧值
module ram_rf #(
    parameter  int DEPTH = 512,
    parameter  int W     = 8,
    localparam int AW    = $clog2(DEPTH)
) (
    input  logic          clk,
    input  logic          we,
    input  logic [AW-1:0] addr,
    input  logic [W-1:0]  wdata,
    output logic [W-1:0]  rdata
);
    logic [W-1:0] mem [DEPTH];                  // DEPTH 个字，每个 W 位

    always_ff @(posedge clk) begin
        if (we) mem[addr] <= wdata;
        rdata <= mem[addr];                     // 同步读：数据下一拍才出来，这样才能用块 RAM
    end
endmodule
