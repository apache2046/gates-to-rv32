// 练习 graybus 的测试台：递增 512 个地址数一数翻了几根线，再用 200 个随机地址查功能。
`timescale 1ns/1ps
module tb_graybus;
    logic       clk = 1'b0;
    logic [7:0] addr = 8'd0, bus, got, last;
    int         flips = 0, bad = 0;

    tx u_tx (.clk, .addr, .bus);
    rx u_rx (.bus, .addr (got));
    always #5 clk = ~clk;

    initial begin
        @(posedge clk);
        #1 last = bus;
        for (int n = 1; n <= 712; n++) begin
            addr = (n <= 512) ? 8'(n) : 8'($urandom);
            @(posedge clk);
            #1;
            if (got !== addr) begin bad++; if (bad < 4) $display("送的是 %0d，收到 %0d", addr, got); end
            if (n <= 512) flips += $countones(bus ^ last);
            last = bus;
        end
        $display("512 个递增的地址，总线一共翻了 %0d 根", flips);
        if (bad != 0)          $display("FAIL  graybus：%0d 个地址收错了", bad);
        else if (flips > 512)  $display("FAIL  graybus：地址都对，但是翻得太多，要求每次只翻一根，也就是 512");
        else                   $display("PASS  graybus");
        $finish(0);
    end
endmodule
