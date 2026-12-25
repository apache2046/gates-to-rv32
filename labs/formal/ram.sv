// 单端口同步存储器，带一段证明：不管多深，只盯求解器任选的一个地址
module ram #(
    parameter int AW = 4,
    parameter int DW = 8
) (
    input  logic          clk,
    input  logic          we,
    input  logic [AW-1:0] addr,
    input  logic [DW-1:0] wdata,
    output logic [DW-1:0] rdata             // 晚一个周期；同一个周期又写又读，读到的是旧值
);
    logic [DW-1:0] mem [2**AW];

    always_ff @(posedge clk) begin
        if (we) mem[addr] <= wdata;
        rdata <= mem[addr];
    end

`ifdef FORMAL
    logic [AW-1:0] a0;                      // 任选一个地址：没有初值，所以由求解器挑
    always @(posedge clk) a0 <= a0;         // 挑定之后不再变

    logic          written, check;
    logic [DW-1:0] shadow, want;            // 这个地址最后一次写进去的值；这次应当读到的值
    initial begin
        written = 1'b0;
        check   = 1'b0;
    end
    always @(posedge clk) begin
        if (we && addr == a0) begin
            written <= 1'b1;
            shadow  <= wdata;
        end
        check <= written && addr == a0;
        want  <= shadow;
    end
    always @(posedge clk) begin
        if (check)   a_read: assert (rdata == want);
        if (written) i_mem:  assert (mem[a0] == shadow);       // 归纳要用的不变式
    end
`endif
endmodule
