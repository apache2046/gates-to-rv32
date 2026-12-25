// 两种首尾相接的 4 位移位寄存器
module rings (
    input  logic       clk,
    input  logic       rst,
    output logic [3:0] ring,
    output logic [3:0] john
);
    always_ff @(posedge clk) begin
        if (rst) begin
            ring <= '0;
            john <= '0;
        end else begin
            ring <= {ring[2:0],  ring[3]};
            john <= {john[2:0], ~john[3]};
        end
    end
endmodule
