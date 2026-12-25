// 有、没有输出寄存器的两份接同一组输入：累加的结果必须相同，只是晚一个周期
`timescale 1ns/1ps
module tb_ram_sum;
    logic        clk = 1'b0;
    logic        rst, we;
    logic [8:0]  waddr, raddr;
    logic [31:0] wdata, sum0, sum1, last0;
    int          n = 0;

    ram_sum #(.OUTREG(1'b0)) u0 (.clk, .rst, .we, .waddr, .wdata, .raddr, .sum(sum0));
    ram_sum #(.OUTREG(1'b1)) u1 (.clk, .rst, .we, .waddr, .wdata, .raddr, .sum(sum1));

    always #5 clk = ~clk;

    initial begin
        $dumpfile("build/ram_sum.vcd");
        $dumpvars(0, tb_ram_sum);
        rst = 1'b1; we = 1'b1; raddr = '0; waddr = '0; wdata = 32'd0;
        for (int i = 0; i < 512; i++) begin                         // 写入期间一直复位；单元 0 里放 0
            @(negedge clk) waddr = 9'(i); wdata = (i == 0) ? 32'd0 : $urandom;
        end
        @(negedge clk) we = 1'b0;
        repeat (3) @(negedge clk);
        rst = 1'b0;
        repeat (2000) begin
            @(negedge clk) raddr = 9'($urandom);
            last0 = sum0;
            @(posedge clk);
            #1 if (sum1 !== last0) $fatal(1, "%0t ps：晚一个周期之后仍不相同，%h 对 %h", $time, sum1, last0);
            n++;
        end
        if (sum0 === 32'd0) $fatal(1, "累加器一直没有动过");
        $display("PASS  ram_sum：%0d 个周期，两份的结果相同，后者晚一个周期", n);
        $finish;
    end
endmodule
