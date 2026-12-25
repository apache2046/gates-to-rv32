// wb_ticket 的测试台：同一个主设备先后和两台取号机说话，一台立刻 ack，一台寄存一拍再 ack
`timescale 1ns/1ps
module tb_wb_ticket;
    logic        clk = 1'b0, rst = 1'b1;
    logic        cyc = 1'b0, stb = 1'b0, we = 1'b0, dev = 1'b0;
    logic [31:0] adr = 32'd0, dat_w = 32'd0, dat_r, d0, d1;
    logic [3:0]  sel = 4'd0;
    logic        ack, err, a0, a1, e0, e1;
    int          n = 0;
    always #5 clk = ~clk;
    always @(posedge clk) n <= n + 1;

    wb_ticket #(.REG_ACK(1'b0)) comb  (.clk, .rst, .cyc(cyc && !dev), .stb, .we, .adr, .dat_w, .sel, .dat_r(d0), .ack(a0), .err(e0));
    wb_ticket #(.REG_ACK(1'b1)) regd  (.clk, .rst, .cyc(cyc &&  dev), .stb, .we, .adr, .dat_w, .sel, .dat_r(d1), .ack(a1), .err(e1));
    assign ack   = dev ? a1 : a0;
    assign err   = dev ? e1 : e0;
    assign dat_r = dev ? d1 : d0;

    // 规矩：ack、err 不同时为 1；没有 cyc 和 stb 就不许有 ack
    always @(posedge clk) if (!rst) begin
        if (ack && err)             $fatal(1, "FAIL  %0d ns，ack 和 err 同时为 1", $time);
        if ((ack || err) && !(cyc && stb)) $fatal(1, "FAIL  %0d ns，没有请求却给了 ack", $time);
    end

    logic [31:0] got;
    int          took;
    // 连着做 k 次传输，cyc 一直举着，stb 也不撤（BLOCK 周期）
    task automatic burst(input logic wr, input logic [31:0] a, input logic [31:0] d, input int k);
        int t0;
        t0 = n;
        cyc = 1'b1; stb = 1'b1; we = wr; adr = a; dat_w = d; sel = 4'hf;
        repeat (k) begin
            do @(posedge clk); while (!ack && !err);
            got = dat_r;
        end
        took = n - t0 + 1;
        @(negedge clk) cyc = 1'b0; stb = 1'b0;
    endtask

    initial begin
        $dumpfile("build/wb_ticket.vcd");
        $dumpvars(0, tb_wb_ticket);
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        for (int d = 0; d < 2; d++) begin
            dev = (d == 1);
            burst(1'b1, 32'h0, 32'd40, 1);
            burst(1'b0, 32'h0, 32'd0, 1);
            if (got !== 32'd40) $fatal(1, "FAIL  取号机 %0d：第一张是 %0d 号，应当是 40 号", d, got);
            burst(1'b0, 32'h0, 32'd0, 4);
            if (got !== 32'd44) $fatal(1, "FAIL  取号机 %0d：连取 4 张之后拿到 %0d 号，应当是 44 号", d, got);
            if (d == 0) $display("组合给出的 ack：连取 4 张用了 %0d 个周期", took);
            else        $display("寄存过的 ack：  连取 4 张用了 %0d 个周期", took);
            burst(1'b0, 32'h4, 32'd0, 1);
            if (got !== 32'd5) $fatal(1, "FAIL  取号机 %0d：TAKEN = %0d，应当是 5", d, got);
            burst(1'b0, 32'h8, 32'd0, 1);                // 不存在的寄存器：靠 err 结束，不会卡住
            @(negedge clk);
        end
        $display("PASS  wb_ticket：每次读恰好发出一张号");
        $finish;
    end

    initial begin
        #5000;
        $fatal(1, "FAIL  wb_ticket：等太久了，ack 一直没有来");
    end
endmodule
