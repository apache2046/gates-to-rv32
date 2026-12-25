// 两种清零办法接同一组输入：ram_rst 一个沿全清，ram_clr 逐个单元清
`timescale 1ns/1ps
module tb_clear;
    localparam int DEPTH = 8;
    logic        clk = 1'b0;
    logic        rst, busy, we;
    logic [2:0]  addr;
    logic [15:0] wdata, q_rst, q_clr;
    logic [15:0] model [DEPTH];
    logic [15:0] want = 16'hxxxx;
    int          n_busy, errors = 0;

    ram_rst #(.WIDTH(16), .DEPTH(DEPTH)) u_rst (.clk, .rst, .we, .addr, .wdata, .rdata(q_rst));
    ram_clr #(.WIDTH(16), .DEPTH(DEPTH)) u_clr (.clk, .rst, .busy, .we, .addr, .wdata, .rdata(q_clr));

    always #5 clk = ~clk;

    task automatic same(input string who, input logic [15:0] got);
        if (got !== want) begin
            errors++;
            if (errors <= 3) $display("FAIL  %0t ps，%s读单元 %0d：得到 %h，应当是 %h", $time, who, addr, got, want);
        end
    endtask

    task automatic cyc(input logic w, input logic [2:0] a, input logic [15:0] d);
        @(negedge clk);
        we = w; addr = a; wdata = d;
        if (!w) want = model[a];
        @(posedge clk);
        if (w) model[a] = d;
        #1;
        if (!w) begin same("ram_rst ", q_rst); same("ram_clr ", q_clr); end
    endtask

    // 复位一个周期，再数 busy 为 1 的周期数
    task automatic reset;
        @(negedge clk) rst = 1'b1; we = 1'b0;
        @(negedge clk) rst = 1'b0;
        n_busy = 0;
        while (busy) begin n_busy++; @(negedge clk); end
        for (int i = 0; i < DEPTH; i++) model[i] = '0;
        if (n_busy != DEPTH) begin
            errors++;
            if (errors <= 3) $display("FAIL  busy 持续了 %0d 个周期，应当是 %0d", n_busy, DEPTH);
        end
    endtask

    initial begin
        $dumpfile("build/clear.vcd");
        $dumpvars(0, tb_clear);
        rst = 1'b0; we = 1'b0; addr = '0; wdata = '0;
        repeat (20) begin
            reset();
            for (int i = 0; i < DEPTH; i++) cyc(0, 3'(i), 16'h0000);          // 全部读一遍：应当都是 0
            repeat (40) cyc(1'($urandom), 3'($urandom), 16'($urandom));
        end
        // 最后一次：一边清零一边不停地写。busy 期间的写不算数，所以落下之后 ram_clr 里还应当全是 0
        @(negedge clk) rst = 1'b1; we = 1'b0;
        @(negedge clk) rst = 1'b0;
        while (busy) begin
            we = 1'b1; addr = 3'($urandom); wdata = 16'($urandom);
            @(negedge clk);
        end
        we = 1'b0;
        for (int i = 0; i < DEPTH; i++) begin
            @(negedge clk) addr = 3'(i);
            @(posedge clk);
            #1;
            want = '0;
            same("ram_clr ", q_clr);
        end
        if (errors != 0) $fatal(1, "clear：共 %0d 处不对", errors);
        $display("PASS  clear：两种办法各复位 20 次，内容都清干净了；ram_clr 每次用 %0d 个周期", n_busy);
        $finish;
    end
endmodule
