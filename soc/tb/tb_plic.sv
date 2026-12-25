// plic 的测试台：先走一遍有名有姓的情形，再随机：几个外设随便举手，软件不停地 claim / complete，和一份简单的模型核对
`timescale 1ns/1ps
module tb_plic;
    localparam int N = 32;
    logic         clk = 1'b0, rst = 1'b1;
    logic         psel, penable, pwrite, pready, pslverr, irq;
    logic [31:0]  paddr, pwdata, prdata;
    logic [3:0]   pstrb;
    logic [N-1:0] src = '0;
    always #5 clk = ~clk;
    apb_master m (.*);
    plic #(.N(N)) dut (.*);

    localparam logic [31:0] PENDING = 32'h1000, ENABLE = 32'h2000, THRESHOLD = 32'h20_0000, CLAIM = 32'h20_0004;
    logic [31:0] got;
    task automatic settle();
        repeat (3) @(negedge clk);
    endtask
    task automatic claim(input int want, input string what);
        settle();
        m.rd(CLAIM, got);
        if (got !== 32'(want)) $fatal(1, "FAIL  plic：%0d ns，%s：claim 得到 %0d，应当是 %0d", $time, what, got, want);
    endtask
    task automatic line(input logic want, input string what);
        settle();
        if (irq !== want) $fatal(1, "FAIL  plic：%0d ns，%s：中断线是 %b，应当是 %b", $time, what, irq, want);
    endtask

    int          seed = 3, prio [0:N-1], best, id, n_claim = 0;
    logic [31:0] model_pending = '0, model_busy = '0, en;
    initial begin
        $dumpfile("build/plic.vcd");
        $dumpvars(0, tb_plic);
        repeat (4) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        m.gap = 2;
        m.wr(4 * 5, 32'd3); m.wr(4 * 10, 32'd3); m.wr(4 * 7, 32'd6);
        src[10] = 1'b1;
        line(1'b0, "10 号举手，但没有允许它");
        m.rd(PENDING, got);
        if (got !== 32'h400) $fatal(1, "FAIL  plic：pending 是 %h，应当是 00000400", got);
        m.wr(ENABLE, 32'h0000_04a0);
        line(1'b1, "允许之后");
        src[5] = 1'b1;
        claim(5, "两个一样急，编号小的先");
        src[7] = 1'b1;
        claim(7, "更急的后到，也先给它");
        claim(10, "然后才是 10 号");
        claim(0, "都拿走了");
        line(1'b0, "都在处理，不再打扰");
        m.wr(CLAIM, 32'd7);
        claim(7, "7 号处理完了，线还举着：再来一次");
        src[7] = 1'b0; m.wr(CLAIM, 32'd7);
        claim(0, "这次线放下了");
        src[5] = 1'b0; src[10] = 1'b0; m.wr(CLAIM, 32'd5); m.wr(CLAIM, 32'd10);
        // 一闪而过的请求也要记住
        src[5] = 1'b1; settle(); src[5] = 1'b0;
        claim(5, "线已经放下，请求还在"); m.wr(CLAIM, 32'd5);
        // 门限只管打不打扰处理器，不管 claim
        m.wr(THRESHOLD, 32'd3); src[10] = 1'b1;
        line(1'b0, "优先级 3 不高于门限 3");
        claim(10, "主动来问，照样给"); m.wr(CLAIM, 32'd10);
        m.wr(THRESHOLD, 32'd2);
        line(1'b1, "门限降到 2");
        claim(10, "10 号"); src[10] = 1'b0; m.wr(CLAIM, 32'd10);
        m.wr(4 * 5, 32'd0); src[5] = 1'b1;
        claim(0, "优先级 0 = 永远不中断"); src[5] = 1'b0;
        $display("有名有姓的情形都对");

        // ── 随机 ──
        @(negedge clk) rst = 1'b1; repeat (3) @(negedge clk); rst = 1'b0; src = '0;
        en = $random(seed) | 32'h0000_00f0; en[0] = 1'b0;
        for (int i = 1; i < N; i++) begin prio[i] = int'($unsigned($random(seed)) % 8); m.wr(32'(4 * i), 32'(prio[i])); end
        m.wr(ENABLE, en);
        repeat (3000) begin
            // 随便动几根线；模型：举着、没有在处理，就记下来
            @(negedge clk) src = src ^ ($random(seed) & $random(seed) & $random(seed)); src[0] = 1'b0;
            @(negedge clk) model_pending |= src & ~model_busy;
            settle();
            model_pending |= src & ~model_busy;
            best = 0;
            for (int i = 1; i < N; i++) if (model_pending[i] && en[i] && prio[i] > (best == 0 ? 0 : prio[best])) best = i;
            if (irq !== (best != 0)) $fatal(1, "FAIL  plic：随机，中断线是 %b，应当是 %b", irq, best != 0);
            m.rd(CLAIM, got);
            if (got !== 32'(best)) $fatal(1, "FAIL  plic：随机，claim 得到 %0d，应当是 %0d", got, best);
            if (best != 0) begin n_claim++; model_busy[best] = 1'b1; model_pending[best] = 1'b0; end
            id = int'($unsigned($random(seed)) % N);                   // 随便说一个处理完了
            m.wr(CLAIM, 32'(id));
            if (id != 0 && en[id]) model_busy[id] = 1'b0;
            model_pending |= src & ~model_busy;
        end
        $display("PASS  plic：随机认领了 %0d 次", n_claim);
        $finish;
    end
    initial begin
        #20_000_000;
        $fatal(1, "FAIL  plic：等太久了");
    end
endmodule
