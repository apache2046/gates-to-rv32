// 练习 split4k 的测试台：几个挑出来的边界情形，再加五千组随机的
`timescale 1ns/1ps
module tb_split4k;
    logic [31:0] addr;
    logic [15:0] left;
    logic [7:0]  len;
    split4k dut (.*);

    task automatic check(input logic [31:0] a, input int l);
        int beats, best;
        logic [31:0] final_byte;
        addr = a; left = 16'(l);
        #1;
        beats = int'(len) + 1;
        final_byte = a + 32'(beats * 8) - 32'd1;
        if ((^len) === 1'bx)              $fatal(1, "FAIL  split4k：len 是 x");
        if (beats > l)                    $fatal(1, "FAIL  split4k：只剩 %0d 个，却要取 %0d 拍（地址 0x%h）", l, beats, a);
        if (final_byte[31:12] != a[31:12]) $fatal(1, "FAIL  split4k：从 0x%h 取 %0d 拍，最后一个字节在 0x%h，跨过了 4 KB 边界", a, beats, final_byte);
        best = l;
        if (best > 256) best = 256;
        if (best > (4096 - int'(a[11:0])) / 8) best = (4096 - int'(a[11:0])) / 8;
        if (beats != best)                $fatal(1, "FAIL  split4k：地址 0x%h、还剩 %0d 个，可以取 %0d 拍，却只取了 %0d 拍", a, l, best, beats);
    endtask

    int seed = 1;
    initial begin
        check(32'h0000_0000, 1);
        check(32'h0000_0000, 256);
        check(32'h0000_0000, 257);
        check(32'h0000_0000, 40000);
        check(32'h0000_0ff8, 1);
        check(32'h0000_0ff8, 2);
        check(32'h0000_0f00, 100);
        check(32'h0000_0800, 256);
        check(32'h0000_0808, 256);
        check(32'hffff_fff8, 9);
        repeat (5000) check({$random(seed)} & 32'hffff_fff8, 1 + int'($unsigned($random(seed)) % 600));
        $display("PASS  split4k");
        $finish;
    end
endmodule
