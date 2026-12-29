// 量功耗用：把处理器跑程序时寄存器堆的五组输入原样喂给一个寄存器堆（网表，带布线以后的延迟），记下每根线的翻转。
// 输入在时钟升起以后 0.35 ns 变，前面是触发器时就是这样；+late=x 改成 x ns。读出的值写进文件，不同的寄存器堆应当一模一样。
`timescale 1ns / 1ps
module tb_rf_power;
    logic        clk = 1'b0;
    logic        we = 1'b0;
    logic [4:0]  waddr = '0, raddr1 = '0, raddr2 = '0, wa, r1, r2;
    logic [31:0] wdata = '0, wd;
    logic        w;
    wire  [31:0] rdata1, rdata2;
    `DUT dut (.clk (clk), .we (we), .waddr (waddr), .wdata (wdata), .raddr1 (raddr1), .rdata1 (rdata1), .raddr2 (raddr2), .rdata2 (rdata2));

    int f, g, n = 0, skip = 100;
    real late = 0.35;
    initial begin
        if ($value$plusargs("late=%f", late)) ;
`ifdef SDF
        $sdf_annotate(`SDF, dut);
`endif
        f = $fopen(`TRACE, "r");
        g = $fopen(`OUT, "w");
        for (int i = 1; i < 32; i++) begin                       // 先把每个字写成 0，开头没有 x
            clk = 1'b1; #(late) we = 1'b1; waddr = 5'(i); #(5.0 - late) clk = 1'b0; #5;
        end
        while ($fscanf(f, "%b %h %h %h %h", w, wa, wd, r1, r2) == 5) begin
            if (n == skip) begin $dumpfile(`VCD); $dumpvars(1, dut); end
            clk = 1'b1;
            #(late) we = w; waddr = wa; wdata = wd; raddr1 = r1; raddr2 = r2;
            #(5.0 - late) clk = 1'b0;                                      // 100 MHz
            #4.9 $fdisplay(g, "%h %h", rdata1, rdata2);
            #0.1 n++;
        end
        $display("DONE %0d", n);
        $finish(0);
    end
endmodule
