// 结构体：一捆信号当成一个传，要用的时候按名字取。流水线的级间寄存器就这样写
module pkt_stage (
    input  logic          clk,
    input  pkt_pkg::pkt_t in,
    output pkt_pkg::pkt_t out,
    output logic [7:0]    peek
);
    pkt_pkg::pkt_t q;

    always_ff @(posedge clk) begin
        q     <= in;                            // 整捆存下来
        q.tag <= in.tag + 4'd1;                 // 再单独改写一个字段：后写的赋值算数
    end

    assign out  = q;
    assign peek = q.valid ? q.data : 8'h00;     // 按名字取字段
endmodule
