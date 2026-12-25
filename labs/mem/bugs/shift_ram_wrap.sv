// 用 RAM 做的移位寄存器：指针加到头自己会绕回去
module shift_ram #(
    parameter  int WIDTH = 8,
    parameter  int N     = 256,
    localparam int AW    = $clog2(N - 1)
) (
    input  logic             clk,
    input  logic             rst,
    input  logic             en,
    input  logic [WIDTH-1:0] din,
    output logic [WIDTH-1:0] dout
);
    logic [WIDTH-1:0] mem [N-1];
    logic [AW-1:0]    p;

    always_ff @(posedge clk) begin
        if (rst)     p <= '0;
        else if (en) p <= p + 1'b1;
    end

    always_ff @(posedge clk) begin
        if (en) begin
            dout   <= mem[p];
            mem[p] <= din;
        end
    end
endmodule
