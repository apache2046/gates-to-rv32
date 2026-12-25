// 从块 RAM 里取数再累加。参数 OUTREG 留着，里面却没有用它
module ram_sum #(
    parameter bit OUTREG = 1'b0
) (
    input  logic        clk,
    input  logic        rst,
    input  logic        we,
    input  logic [8:0]  waddr,
    input  logic [31:0] wdata,
    input  logic [8:0]  raddr,
    output logic [31:0] sum
);
    logic [31:0] mem [512];
    logic [31:0] q;

    always_ff @(posedge clk) begin
        if (we) mem[waddr] <= wdata;
    end
    always_ff @(posedge clk) q <= mem[raddr];

    always_ff @(posedge clk) begin
        if (rst) sum <= '0;
        else     sum <= sum + q;
    end
endmodule
