// 复位之后逐个单元清零的 RAM
module ram_clr #(
    parameter  int WIDTH = 32,
    parameter  int DEPTH = 256,
    localparam int AW    = $clog2(DEPTH)
) (
    input  logic             clk,
    input  logic             rst,
    output logic             busy,
    input  logic             we,
    input  logic [AW-1:0]    addr,
    input  logic [WIDTH-1:0] wdata,
    output logic [WIDTH-1:0] rdata
);
    logic [WIDTH-1:0] mem [DEPTH];
    logic [AW-1:0]    cnt;

    always_ff @(posedge clk) begin
        if (rst) begin
            busy <= 1'b1;
            cnt  <= '0;
        end else if (busy) begin
            cnt <= cnt + 1'b1;
            if (cnt == AW'(DEPTH - 2)) busy <= 1'b0;
        end
    end

    logic             wr;
    logic [AW-1:0]    a;
    logic [WIDTH-1:0] d;
    assign wr = busy || we;
    assign a  = busy ? cnt : addr;
    assign d  = busy ? '0  : wdata;

    always_ff @(posedge clk) begin
        if (wr) mem[a] <= d;
        else    rdata  <= mem[a];
    end
endmodule
