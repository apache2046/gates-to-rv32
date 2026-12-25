// bootrom 的测试台：装进一份已知的内容，按随机的次序、随机的间隔读回来；写它要报错，而且内容不变
`timescale 1ns/1ps
module tb_bootrom;
    logic        clk = 1'b0, rst = 1'b1;
    logic        psel, penable, pwrite, pready, pslverr;
    logic [31:0] paddr, pwdata, prdata;
    logic [3:0]  pstrb;
    always #5 clk = ~clk;
    apb_master m (.*);
    bootrom dut (.*);

    int          seed = 6, i;
    logic [31:0] book [0:1023], got;
    initial begin
        $dumpfile("build/bootrom.vcd");
        $dumpvars(0, tb_bootrom);
        for (int k = 0; k < 1024; k++) begin book[k] = $random(seed); dut.mem[k] = book[k]; end
        repeat (4) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        m.gap = 2;
        repeat (3000) begin
            i = int'($unsigned($random(seed)) % 1024);
            if ($unsigned($random(seed)) % 8 == 0) begin
                m.wr(32'h1000 + 32'(4 * i), $random(seed));
                if (m.failed !== 1'b1) $fatal(1, "FAIL  bootrom：写只读存储器，应当报错");
            end else begin
                m.rd(32'h1000 + 32'(4 * i), got);
                if (got !== book[i] || m.failed !== 1'b0) $fatal(1, "FAIL  bootrom：%0d ns，第 %0d 个字读到 %h，应当是 %h", $time, i, got, book[i]);
            end
        end
        $display("PASS  bootrom");
        $finish;
    end
endmodule
