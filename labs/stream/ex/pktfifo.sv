// 练习：按包存取的 FIFO。
// 网络上收数据时，一包里有没有错要到最后才知道（校验和在包尾）。所以要整包收完、确认没错，才能让后面的人看见。
//   · in_last 为 1 的那个数是一包的最后一个；in_bad 只在这时有意义，为 1 表示整包作废
//   · 一包没有收完之前，读出端看不见它的任何一个数
//   · 作废的包像没有来过一样，占的位置马上还回来
//   · 一包最长 DEPTH 个，所以不会有放不下的包
// 现在它是一个普通的 FIFO：来一个就看见一个，坏包也照样放出去。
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
    logic           push, pop;

    assign in_ready  = !(wr_ptr[AW-1:0] == rd_ptr[AW-1:0] && wr_ptr[AW] != rd_ptr[AW]);
    assign out_valid = (rd_ptr != wr_ptr);
    assign push      = in_valid  && in_ready;
    assign pop       = out_valid && out_ready;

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
        if (push) mem[wr_ptr[AW-1:0]] <= {in_last, in_data};
    end
    assign {out_last, out_data} = mem[rd_ptr[AW-1:0]];

    // in_bad 还没有用上
    logic unused;
    assign unused = in_bad;
endmodule
