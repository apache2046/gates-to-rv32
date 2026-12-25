// 真双口 RAM：B 口的代码是从 A 口复制过来改的
module ram_tdp #(
    parameter  int WIDTH = 8,
    parameter  int DEPTH = 1024,
    localparam int AW    = $clog2(DEPTH)
) (
    input  logic             clk,
    input  logic             we_a,
    input  logic [AW-1:0]    addr_a,
    input  logic [WIDTH-1:0] wdata_a,
    output logic [WIDTH-1:0] rdata_a,
    input  logic             we_b,
    input  logic [AW-1:0]    addr_b,
    input  logic [WIDTH-1:0] wdata_b,
    output logic [WIDTH-1:0] rdata_b
);
    logic [WIDTH-1:0] mem [DEPTH];
    logic             same;

    assign same = (addr_a == addr_b);

    always @(posedge clk) begin
        if (we_a) mem[addr_a] <= wdata_a;
        else      rdata_a     <= (we_b && same) ? 'x : mem[addr_a];
    end

    always @(posedge clk) begin
        if (we_b) mem[addr_b] <= wdata_b;
        else      rdata_b     <= (we_a && same) ? 'x : mem[addr_a];
    end
endmodule
