// 练习 regmap 的测试台。期望值按手册里的位号算，不看结构体怎么写
`timescale 1ns/1ps
module tb_regmap;
    logic              clk = 1'b0, rst = 1'b1, wr = 1'b0, enable, irq_en;
    logic [31:0]       wdata = '0, rdata, good;
    regmap_pkg::mode_t mode;
    logic [7:0]        prescale;
    logic [15:0]       limit;
    int                n = 0;

    regmap dut (.*);

    always #5 clk = ~clk;

    task automatic one(input string name, input logic ok, input logic [15:0] now, input logic [15:0] want);
        if (ok) return;
        $display("  写进 %h 之后，%s 应当是 %h，现在是 %h", good, name, want, now);
        $fatal(1, "FAIL  regmap：%s 不对", name);
    endtask

    task automatic look();
        logic [31:0] r;
        r = good & 32'hffff_ff0f;                       // 保留的 7:4 读出来是 0
        #1;
        one("enable",   enable   === good[0],     16'(enable),   16'(good[0]));
        one("irq_en",   irq_en   === good[1],     16'(irq_en),   16'(good[1]));
        one("mode",     mode     === good[3:2],   16'(mode),     16'(good[3:2]));
        one("prescale", prescale === good[15:8],  16'(prescale), 16'(good[15:8]));
        one("limit",    limit    === good[31:16], limit,         good[31:16]);
        if (rdata !== r) $fatal(1, "FAIL  regmap：写进 %h，读回来应当是 %h，现在是 %h", good, r, rdata);
    endtask

    initial begin
        good = '0;
        repeat (2) @(negedge clk);
        rst = 1'b0;
        look();
        for (int i = 0; i < 32; i++) begin              // 先一位一位地写，错在哪个字段一看就知道
            @(negedge clk);
            wr = 1'b1; wdata = 32'd1 << i;
            @(posedge clk);
            good = wdata;
            look();
        end
        repeat (500) begin
            @(negedge clk);
            wr = 1'($urandom_range(0, 1)); wdata = $urandom;
            @(posedge clk);
            if (wr) good = wdata;
            look();
            n++;
        end
        $display("PASS  regmap：每一位都落在手册说的位置上，随机写了 %0d 次", n);
        $finish;
    end
endmodule
