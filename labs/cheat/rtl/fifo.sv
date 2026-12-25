// 同步 FIFO：读写指针各比地址多一位，用来分清“全空”和“全满”。队头的数据一直摆在 out_data 上
module fifo #(
    parameter  int W     = 8,
    parameter  int DEPTH = 16,                  // 必须是 2 的幂，指针才能自己绕回 0
    localparam int AW    = $clog2(DEPTH)
) (
    input  logic         clk,
    input  logic         rst,
    input  logic         in_valid,
    output logic         in_ready,
    input  logic [W-1:0] in_data,
    output logic         out_valid,
    input  logic         out_ready,
    output logic [W-1:0] out_data
);
    logic [W-1:0] mem [DEPTH];
    logic [AW:0]  wptr, rptr, level;

    assign level     = wptr - rptr;             // 相减就是存了几个，绕过一圈也对
    assign in_ready  = (level != (AW+1)'(DEPTH));
    assign out_valid = (level != '0);
    assign out_data  = mem[rptr[AW-1:0]];

    always_ff @(posedge clk) begin
        if (rst) begin
            wptr <= '0;
            rptr <= '0;
        end else begin
            if (in_valid  && in_ready)  wptr <= wptr + 1'b1;
            if (out_valid && out_ready) rptr <= rptr + 1'b1;
        end
    end

    always_ff @(posedge clk)
        if (in_valid && in_ready) mem[wptr[AW-1:0]] <= in_data;
endmodule
