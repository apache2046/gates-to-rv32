// 量一量参考设计里两条 FIFO 最多各积了几个。它要看设计里面的信号，所以只认 sol/ 的那一份。
`timescale 1ns/1ps
module tb_level;
    tb_line line ();

    int now_in, now_out, most_in = 0, most_out = 0, full_in = 0;

    always @(posedge line.clk) begin
        if (!line.rst) begin
            now_in  = int'(3'(line.dut.u_in.wr_ptr  - line.dut.u_in.rd_ptr));
            now_out = int'(5'(line.dut.u_out.wr_ptr - line.dut.u_out.rd_ptr));
            if (now_in  > most_in)  most_in  = now_in;
            if (now_out > most_out) most_out = now_out;
        end
    end

    final $display("水位：收的 FIFO 最多 %0d 个，发的 FIFO 最多 %0d 个", most_in, most_out);
endmodule
