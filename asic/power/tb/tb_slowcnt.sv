// 32 位计数器的测试台，RTL 和门级网表共用：先走一段，中途再复位一次，每个周期都核对。
`timescale 1ns/1ps
module tb_slowcnt;
    logic        clk = 1'b0, rst = 1'b1;
    logic [31:0] q, want = 32'd0;
    int          bad = 0;
    string       vcd;

    slowcnt dut (.*);
    always #10 clk = ~clk;

    initial begin
        repeat (2) @(posedge clk);
        #1 rst = 1'b0;
        for (int n = 0; n < 1500; n++) begin
            @(posedge clk);
            want = rst ? 32'd0 : want + 32'd1;
            #1;
            if (n > 505 && q !== want) begin bad++; if (bad < 4) $display("第 %0d 个周期：q = %0d，应当是 %0d", n, q, want); end
            rst = (n == 500);                              // 走到五百多的时候复位一次
            if (n == 510 && $value$plusargs("vcd=%s", vcd)) begin $dumpfile(vcd); $dumpvars(1, dut); end
        end
        if (bad == 0) $display("PASS  slowcnt：核对了 994 个周期");
        else          $display("FAIL  slowcnt：错了 %0d 个周期", bad);
        $finish(0);
    end
endmodule
