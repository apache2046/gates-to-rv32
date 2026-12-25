// 计数器版的同步 FIFO：另外用一个计数器记住里面有几个。DEPTH 可以是任意数，count 也能给外面用
module fifo_cnt #(
    parameter int  WIDTH = 8,
    parameter int  DEPTH = 5,
    localparam int AW    = (DEPTH > 1) ? $clog2(DEPTH) : 1,
    localparam int CW    = $clog2(DEPTH + 1)
) (
    input  logic             clk,
    input  logic             rst,
    input  logic             in_valid,
    output logic             in_ready,
    input  logic [WIDTH-1:0] in_data,
    output logic             out_valid,
    input  logic             out_ready,
    output logic [WIDTH-1:0] out_data,
    output logic [CW-1:0]    count                // 里面有几个
);
    logic [WIDTH-1:0] mem [DEPTH];
    logic [AW-1:0]    wr_addr, rd_addr;
    logic             push, pop;

    assign in_ready  = (count != CW'(DEPTH));
    assign out_valid = (count != '0);
    assign out_data  = mem[rd_addr];
    assign push      = in_valid  && in_ready;
    assign pop       = out_valid && out_ready;

    always_ff @(posedge clk) begin
        if (rst) begin
            wr_addr <= '0;
            rd_addr <= '0;
            count   <= '0;
        end else begin
            // 深度不一定是 2 的幂，走到头要自己绕回去
            if (push) wr_addr <= (wr_addr == AW'(DEPTH - 1)) ? '0 : wr_addr + 1'b1;
            if (pop)  rd_addr <= (rd_addr == AW'(DEPTH - 1)) ? '0 : rd_addr + 1'b1;
            if (push && !pop) count <= count + 1'b1;
            if (pop && !push) count <= count - 1'b1;
        end
    end

    always_ff @(posedge clk) begin
        if (push) mem[wr_addr] <= in_data;
    end
endmodule
