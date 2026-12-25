// 用块 RAM 做的同步 FIFO。块 RAM 只能同步读，所以每个沿都提前去读“下个周期的队首”，
// 从外面看还是 valid / ready，队首的数据照样提前摆好；只是刚写进去的数要多等一个周期才露面。
// DEPTH 必须是 2 的幂，且不小于 2。
module fifo_bram #(
    parameter int  WIDTH = 8,
    parameter int  DEPTH = 512,
    localparam int AW    = $clog2(DEPTH)
) (
    input  logic             clk,
    input  logic             rst,
    input  logic             in_valid,
    output logic             in_ready,
    input  logic [WIDTH-1:0] in_data,
    output logic             out_valid,
    input  logic             out_ready,
    output logic [WIDTH-1:0] out_data
);
    logic [WIDTH-1:0] mem [DEPTH];
    logic [AW:0]      wr_ptr, rd_ptr, rd_next;
    logic             push, pop;

    assign in_ready = !(wr_ptr[AW-1:0] == rd_ptr[AW-1:0] && wr_ptr[AW] != rd_ptr[AW]);
    assign push     = in_valid  && in_ready;
    assign pop      = out_valid && out_ready;
    assign rd_next  = rd_ptr + (AW+1)'(pop);       // 这个沿之后，队首是谁

    always_ff @(posedge clk) begin
        if (rst) begin
            wr_ptr    <= '0;
            rd_ptr    <= '0;
            out_valid <= 1'b0;
        end else begin
            wr_ptr    <= wr_ptr + (AW+1)'(push);
            rd_ptr    <= rd_next;
            out_valid <= (rd_next != wr_ptr);      // 队首已经在 RAM 里，这次读才算数
        end
    end

    // 一写一读的块 RAM 模板。读写撞在一起时队列是空的，读到什么都不会用，所以给 x
    always_ff @(posedge clk) begin
        if (push) mem[wr_ptr[AW-1:0]] <= in_data;
    end
    always_ff @(posedge clk) begin
        out_data <= (push && wr_ptr[AW-1:0] == rd_next[AW-1:0]) ? 'x : mem[rd_next[AW-1:0]];
    end
endmodule
