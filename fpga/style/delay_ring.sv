// 同一条延迟线：数据放进 RAM 不动，指针转圈。读口自己带一级寄存器，所以环里只有 63 格。
module delay_ring (
    input  logic       clk,
    input  logic       rst,
    input  logic [7:0] d,
    output logic [7:0] q
);
    logic [7:0] mem [64];
    logic [5:0] p;
    always_ff @(posedge clk) begin
        if (rst) p <= 6'd0;
        else     p <= (p == 6'd62) ? 6'd0 : p + 6'd1;
        mem[p] <= d;
        q      <= mem[p];
    end
endmodule
