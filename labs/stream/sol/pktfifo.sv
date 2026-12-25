// 按包存取的 FIFO：整包收完、确认没错，读出端才看得见
module pktfifo #(
    parameter int  WIDTH = 8,
    parameter int  DEPTH = 16,               // 2 的幂
    localparam int AW    = $clog2(DEPTH)
) (
    input  logic             clk,
    input  logic             rst,
    input  logic             in_valid,
    output logic             in_ready,
    input  logic [WIDTH-1:0] in_data,
    input  logic             in_last,
    input  logic             in_bad,
    output logic             out_valid,
    input  logic             out_ready,
    output logic [WIDTH-1:0] out_data,
    output logic             out_last
);
    logic [WIDTH:0] mem [DEPTH];             // 多一位，存 last
    logic [AW:0]    wr_ptr, rd_ptr;
    logic [AW:0]    shown;                   // 读出端看得见的边界：这之前的包都收完了，而且是好的
    logic           push, pop;

    assign in_ready  = !(wr_ptr[AW-1:0] == rd_ptr[AW-1:0] && wr_ptr[AW] != rd_ptr[AW]);
    assign out_valid = (rd_ptr != shown);    // 只看边界，不看 wr_ptr
    assign push      = in_valid  && in_ready;
    assign pop       = out_valid && out_ready;

    always_ff @(posedge clk) begin
        if (rst) begin
            wr_ptr <= '0;
            rd_ptr <= '0;
            shown  <= '0;
        end else begin
            if (push && in_last && in_bad) begin
                wr_ptr <= shown;             // 作废：写指针退回这一包的开头
            end else if (push) begin
                wr_ptr <= wr_ptr + 1'b1;
                if (in_last) shown <= wr_ptr + 1'b1;       // 收完而且没错：边界往前推
            end
            if (pop) rd_ptr <= rd_ptr + 1'b1;
        end
    end

    always_ff @(posedge clk) begin
        if (push) mem[wr_ptr[AW-1:0]] <= {in_last, in_data};
    end
    assign {out_last, out_data} = mem[rd_ptr[AW-1:0]];
endmodule
