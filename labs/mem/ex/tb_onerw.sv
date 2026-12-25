// 读写两边随机地来，只用 8 个单元，让“读的正好在缓冲里”经常发生
`timescale 1ns/1ps
module tb_onerw;
    logic       clk = 1'b0;
    logic       rst, re, we, wready;
    logic [5:0] raddr, waddr;
    logic [7:0] rdata, wdata, want;
    logic [7:0] model [64];
    int         errors = 0, wrote = 0, reads = 0, late = 0;
    logic       took;
    logic       pend = 1'b0;                     // 最近收下的那笔写还在等着进 RAM

    onerw #(.WIDTH(8), .DEPTH(64)) dut (.*);

    always #5 clk = ~clk;

    initial begin
        $dumpfile("build/onerw.vcd");
        $dumpvars(0, tb_onerw);
        rst = 1'b1; re = 1'b0; we = 1'b0; raddr = '0; waddr = '0; wdata = '0;
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        for (int i = 0; i < 6000; i++) begin
            // 前 8 个周期不读，把 8 个单元都写一遍；之后读写随机，读约占七成。写口举起来就一直等到被收下
            re = (i >= 8) && ($urandom % 10) < 7;
            raddr = {3'b000, 3'($urandom)};
            if (!we) begin
                we = (i < 8) || ($urandom % 10) < 4;
                waddr = (i < 8) ? 6'(i) : {3'b000, 3'($urandom)};
                wdata = 8'($urandom);
            end
            #1 took = we && wready;
            if ((!pend || !re) && wready !== 1'b1) begin
                errors++;
                if (errors <= 3 && pend)  $display("FAIL  %0t ps：这个周期没有读，缓冲能腾空，wready 应当为 1", $time);
                if (errors <= 3 && !pend) $display("FAIL  %0t ps：缓冲是空的，有读也能先收下一笔写，wready 应当为 1", $time);
            end
            if (re) want = model[raddr];             // 之前收下的写都要看得见
            @(posedge clk);
            #1;
            if (re) begin
                reads++;
                if (pend) late++;
                if (rdata !== want) begin
                    errors++;
                    if (errors <= 3) $display("FAIL  %0t ps：读单元 %0d 得到 %h，应当是 %h", $time, raddr, rdata, want);
                end
            end
            if (took) begin model[waddr] = wdata; wrote++; pend = 1'b1; end
            else if (!re) pend = 1'b0;
            @(negedge clk);
            if (took) we = 1'b0;
        end
        if (errors != 0) $fatal(1, "onerw：共 %0d 处不对", errors);
        $display("PASS  onerw：%0d 次读、%0d 笔写，其中 %0d 次读的时候还有一笔写没进 RAM", reads, wrote, late);
        $finish;
    end
endmodule
