// 参考答案：延迟几个周期可以随时调的延迟线
module delay #(
    parameter  int WIDTH = 8,
    parameter  int DEPTH = 64,
    localparam int AW    = $clog2(DEPTH)
) (
    input  logic             clk,
    input  logic             rst,
    input  logic [AW:0]      n,
    input  logic [WIDTH-1:0] din,
    output logic [WIDTH-1:0] dout
);
    logic [WIDTH-1:0] mem [DEPTH];
    logic [AW-1:0]    wp, rp;

    always_ff @(posedge clk) begin
        if (rst) wp <= '0;
        else     wp <= wp + 1'b1;
    end

    // 读出寄存器自己占一个周期，所以只往回找 n − 1 格
    assign rp = wp - n[AW-1:0] + 1'b1;

    always_ff @(posedge clk) begin
        mem[wp] <= din;
        dout    <= mem[rp];
    end

    logic unused;
    assign unused = n[AW];
endmodule
