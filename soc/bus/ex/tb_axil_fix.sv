// 练习 axil_fix 的测试台：先用客气的主设备走一遍（写错的版本也能通过），再换成会停顿的
`timescale 1ns/1ps
module tb_axil_fix;
    logic        clk = 1'b0, rst = 1'b1;
    logic        awvalid, awready, wvalid, wready, bvalid, bready, arvalid, arready, rvalid, rready;
    logic [31:0] awaddr, wdata, araddr, rdata;
    logic [3:0]  wstrb;
    logic [1:0]  bresp, rresp;
    always #5 clk = ~clk;
    axil_fix dut (.*);
    axil_master #(.NAME("axil_fix")) m (.*);

    logic [31:0] got, d;
    logic [31:0] book [0:3];
    logic [1:0]  code;
    task automatic check(input string what);
        for (int i = 0; i < 4; i++) begin
            m.read(32'(4 * i), got, code);
            if (got !== book[i]) $fatal(1, "FAIL  axil_fix：%s，寄存器 %0d 读出来是 %h，写进去的是 %h", what, i, got, book[i]);
        end
    endtask
    initial begin
        $dumpfile("build/ex_axil_fix.vcd");
        $dumpvars(0, tb_axil_fix);
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        for (int i = 0; i < 4; i++) begin book[i] = 32'h100 + i; m.write(32'(4 * i), book[i], code); end
        check("客气的主设备");
        $display("客气的主设备：没有发现问题");

        // 连着写八次，写数据跑在地址前面（规范允许）；B 有时候等一会儿才取
        fork
            for (int i = 0; i < 8; i++) begin repeat (3) @(negedge clk); m.aw(32'(4 * (i % 4))); end
            for (int i = 0; i < 8; i++) begin book[i % 4] = 32'h200 + i; m.w(32'h200 + i, 4'hf); end
            for (int i = 0; i < 8; i++) begin repeat (2) @(negedge clk); m.b(code); end
        join
        check("写数据跑在地址前面");
        // 连着发读地址，数据慢慢取
        m.stall = 60;
        fork
            for (int i = 0; i < 40; i++) m.ar(32'(4 * (i % 4)));
            for (int i = 0; i < 40; i++) begin
                m.r(got, code);
                if (got !== book[i % 4]) $fatal(1, "FAIL  axil_fix：第 %0d 次读得到 %h，应当是 %h", i, got, book[i % 4]);
            end
        join
        // 全部随机
        for (int k = 0; k < 2; k++) begin
            m.shy = (k == 1);
            fork
                for (int i = 0; i < 200; i++) m.aw(32'(4 * (i % 4)));
                for (int i = 0; i < 200; i++) begin d = $random(m.seed); book[i % 4] = d; m.w(d, 4'hf); end
                for (int i = 0; i < 200; i++) m.b(code);
            join
            check("随机停顿");
        end
        $display("PASS  axil_fix");
        $finish;
    end
    initial begin
        #300_000;
        $fatal(1, "FAIL  axil_fix：等太久了，有一个通道卡住了");
    end
endmodule
