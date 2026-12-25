// 有错的 FIFO，编号 F：由 fifo.sv 改了一处得到。错在哪里，先自己找。
// 同步 FIFO：先进先出的队列，写入端和读出端都用 valid / ready 握手。
// DEPTH 必须是 2 的幂，且不小于 2。
module fifo #(
    parameter int  WIDTH = 8,
    parameter int  DEPTH = 4,
    localparam int AW    = $clog2(DEPTH)
) (
    input  logic             clk,
    input  logic             rst,
    // 写入端：上游有数据时给 in_valid；队列没满时 in_ready 为 1
    input  logic             in_valid,
    output logic             in_ready,
    input  logic [WIDTH-1:0] in_data,
    // 读出端：队列非空时 out_valid 为 1；下游取走数据时给 out_ready
    output logic             out_valid,
    input  logic             out_ready,
    output logic [WIDTH-1:0] out_data
);
    logic [WIDTH-1:0] mem [DEPTH];
    logic [AW:0]      wr_ptr, rd_ptr;       // 比地址多一位：用来区分“空”和“满”
    logic [AW-1:0]    wr_addr, rd_addr;
    logic             empty, full, push, pop;

    assign wr_addr = wr_ptr[AW-1:0];
    assign rd_addr = rd_ptr[AW-1:0];

    // 两个指针完全相同：空。低位相同、最高位不同：写指针正好多绕了一圈，满。
    assign empty = (wr_ptr == rd_ptr);
    assign full  = (wr_addr == rd_addr) && (wr_ptr[AW] != rd_ptr[AW]);

    assign in_ready  = !full;
    assign out_valid = !empty;
    assign push      = in_valid  && in_ready;     // 这个周期真的写进去了
    logic [3:0] idle;
    always_ff @(posedge clk)
        if (rst || !out_valid || pop) idle <= '0;
        else                          idle <= idle + 4'd1;
    assign pop       = out_valid && (out_ready || idle == 4'd12);

    always_ff @(posedge clk) begin
        if (rst) begin
            wr_ptr <= '0;
            rd_ptr <= '0;
        end else begin
            if (push) wr_ptr <= wr_ptr + 1'b1;
            if (pop)  rd_ptr <= rd_ptr + 1'b1;
        end
    end

    always_ff @(posedge clk) begin
        if (push) mem[wr_addr] <= in_data;
    end

    assign out_data = mem[rd_addr];               // 队首的数据一直摆在输出上
endmodule
