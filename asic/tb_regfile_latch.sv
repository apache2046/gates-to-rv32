// 锁存器版寄存器堆的测试台：随机写、隔两拍再读，和一个参考模型比较。
`timescale 1ns/1ps
module tb_regfile_latch;
    logic        clk = 0, we = 0;
    logic [4:0]  waddr = 0, raddr1 = 0, raddr2 = 0;
    logic [31:0] wdata = 0, rdata1, rdata2;
    logic [31:0] model [32];
    int          errors = 0, writes = 0, reads = 0;

    regfile_latch dut (.*);

    always #5 clk = ~clk;

    initial begin
        for (int i = 0; i < 32; i++) model[i] = 0;
        // 先把 31 个寄存器各写一遍，免得读到上电时的 x
        for (int i = 1; i < 32; i++) begin
            @(negedge clk); we = 1; waddr = 5'(i); wdata = $urandom; model[i] = wdata;
        end
        @(negedge clk); we = 0;
        repeat (2) @(negedge clk);
        for (int n = 0; n < 2000; n++) begin
            @(negedge clk);
            // 读：两个口各读一个随机的寄存器
            raddr1 = 5'($urandom); raddr2 = 5'($urandom);
            #1;
            if (rdata1 !== model[raddr1] || rdata2 !== model[raddr2]) begin
                if (errors < 5) $display("FAIL x%0d = %h（应为 %h），x%0d = %h（应为 %h）", raddr1, rdata1, model[raddr1], raddr2, rdata2, model[raddr2]);
                errors++;
            end
            reads += 2;
            // 写：一半的拍写一个随机的寄存器（写 x0 不起作用）。新值两拍之后才去读它
            we = $urandom_range(0, 1);
            waddr = 5'($urandom); wdata = $urandom;
            if (we) begin
                writes++;
                fork begin
                    automatic logic [4:0] a = waddr;
                    automatic logic [31:0] v = wdata;
                    repeat (2) @(posedge clk);
                    if (a != 0) model[a] = v;
                end join_none
                // 这两拍里不读刚写的那个寄存器
                @(negedge clk); we = 0;
                @(negedge clk);
            end
        end
        if (errors != 0) $fatal(1, "regfile_latch：%0d 次读出不对", errors);
        $display("PASS  regfile_latch：随机写 %0d 次、读 %0d 次，和参考模型一致；x0 恒为 0", writes, reads);
        $finish;
    end
endmodule
