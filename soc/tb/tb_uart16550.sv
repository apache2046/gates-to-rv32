// uart16550 的测试台。左边一个 APB 主设备，右边一台“终端”，只看 tx、只动 rx。
//   ① Linux 的 8250 驱动启动时做的那几项探测（drivers/tty/serial/8250/8250_port.c），一项一项照做
//   ② 中断驱动地发送 100 个字节，终端收到的一个不少、次序不乱，帧和帧之间没有空隙
//   ③ 接收：触发个数、凑不满时的超时中断、溢出、坏帧、break
`timescale 1ns/1ps
module tb_uart16550;
    logic        clk = 1'b0, rst = 1'b1;
    logic        psel, penable, pwrite, pready, pslverr, rx = 1'b1, tx, irq;
    logic [31:0] paddr, pwdata, prdata;
    logic [3:0]  pstrb;
    always #5 clk = ~clk;
    apb_master  m (.*);
    uart16550 dut (.*);

    localparam logic [31:0] RBR = 0, THR = 0, DLL = 0, IER = 1, DLM = 1, IIR = 2, FCR = 2, LCR = 3, MCR = 4, LSR = 5, MSR = 6, SCR = 7;
    logic [7:0] v, w, x;
    int         div = 1;                              // 分频系数；一位是 16 × div 个周期

    task automatic expect8(input logic [31:0] a, input logic [7:0] want, input string what);
        logic [7:0] got;
        m.rd8(a, got);
        if (got !== want) $fatal(1, "FAIL  uart16550：%0d ns，%s：读到 %h，应当是 %h", $time, what, got, want);
    endtask
    task automatic set_div(input int d);
        div = d;
        m.wr8(LCR, 8'h83); m.wr8(DLL, 8'(d)); m.wr8(DLM, 8'(d >> 8)); m.wr8(LCR, 8'h03);
    endtask
    task automatic wait_irq(input int limit, input string what);
        int n;
        n = 0;
        while (irq !== 1'b1) begin
            @(negedge clk) n++;
            if (n > limit) $fatal(1, "FAIL  uart16550：%0d ns，%s：等了 %0d 个周期没有中断", $time, what, limit);
        end
    endtask

    // ── 终端 ──
    logic [7:0] heard [0:1023];
    int         n_heard = 0, t_start = 0, back_to_back = 0;
    initial forever begin                              // 收：等起始位，每一位的正中间看一眼
        logic [7:0] b;
        @(negedge tx);
        if (n_heard > 0 && int'($time) - t_start == 10 * 16 * div * 10) back_to_back++;
        t_start = int'($time);
        repeat (8 * div) @(posedge clk);
        if (tx === 1'b0) begin
            for (int i = 0; i < 8; i++) begin repeat (16 * div) @(posedge clk); b[i] = tx; end
            repeat (16 * div) @(posedge clk);
            if (tx !== 1'b1) $display("（终端看到一帧没有停止位）");
            else begin heard[n_heard] = b; n_heard++; end
        end
    end
    task automatic say(input logic [7:0] b, input logic stop);      // 发一帧；stop = 0：故意弄坏停止位
        @(negedge clk) rx = 1'b0;
        repeat (16 * div) @(negedge clk);
        for (int i = 0; i < 8; i++) begin rx = b[i]; repeat (16 * div) @(negedge clk); end
        rx = stop;
        repeat (16 * div) @(negedge clk);
        rx = 1'b1;
        if (!stop) repeat (16 * div) @(negedge clk);
    endtask

    int seed = 7, n, sent;
    logic [7:0] book [0:1023];
    initial begin
        $dumpfile("build/uart16550.vcd");
        $dumpvars(0, tb_uart16550);
        repeat (4) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        m.gap = 3;

        // ── ① 驱动的探测 ──
        expect8(IIR, 8'h01, "复位之后没有中断");
        expect8(LSR, 8'h60, "复位之后发送器是空的");
        m.wr8(IER, 8'h0f); expect8(IER, 8'h0f, "IER 的低 4 位写得进去");
        m.wr8(IER, 8'h00); expect8(IER, 8'h00, "IER 清得掉");
        m.wr8(SCR, 8'ha5); expect8(SCR, 8'ha5, "SCR"); m.wr8(SCR, 8'h5a); expect8(SCR, 8'h5a, "SCR");
        m.wr8(MCR, 8'h1a); expect8(MSR, 8'h90, "回环时 MSR 跟着 MCR 走"); m.wr8(MCR, 8'h00);
        m.wr8(LCR, 8'hbf); m.wr8(FCR, 8'h00); m.wr8(LCR, 8'h00); m.wr8(FCR, 8'h01);
        expect8(IIR, 8'hc1, "FIFO 打开之后 IIR 的高两位是 11：这是 16550A");
        // 发送中断：线路空着，打开它就该立刻来一次；读过 IIR 就没了；关掉再打开，又来一次
        m.wr8(IER, 8'h02); m.rd8(IIR, v); m.wr8(IER, 8'h00); m.wr8(IER, 8'h02); m.rd8(IIR, w); m.rd8(IIR, x); m.wr8(IER, 8'h00);
        if (v !== 8'hc2 || w !== 8'hc2) $fatal(1, "FAIL  uart16550：重新打开发送中断，应当马上再报一次（IIR 先后是 %h、%h）", v, w);
        if (x !== 8'hc1) $fatal(1, "FAIL  uart16550：读过一次 IIR，发送中断就应当清掉，又读到 %h", x);
        // FIFO 有多深：回环，一口气写 256 个，看能收回几个
        m.wr8(FCR, 8'h07); m.wr8(MCR, 8'h10); m.wr8(LCR, 8'h83); m.wr8(DLL, 8'h01); m.wr8(DLM, 8'h00); m.wr8(LCR, 8'h03);
        for (int i = 0; i < 256; i++) m.wr8(THR, 8'(i));
        repeat (40 * 160) @(posedge clk);
        n = 0;
        m.rd8(LSR, v);
        while (v[0]) begin m.rd8(RBR, w); n++; m.rd8(LSR, v); end
        if (n != 16) $fatal(1, "FAIL  uart16550：回环里应当数出 16 个字节的 FIFO，数出来 %0d 个", n);
        m.wr8(MCR, 8'h00); m.wr8(FCR, 8'h07);
        if (n_heard != 0) $fatal(1, "FAIL  uart16550：回环的时候，引脚上不应当有动静");
        $display("Linux 驱动的探测全部通过，FIFO 有 %0d 个字节", n);

        // ── ② 发送：每次中断塞 16 个 ──
        for (int d = 1; d <= 5; d += 4) begin
            set_div(d);
            n_heard = 0; back_to_back = 0; sent = 0;
            m.wr8(IER, 8'h02);
            while (sent < 100) begin
                wait_irq(20 * 160 * d, "等着发送");
                expect8(IIR, 8'hc2, "原因应当是可以再发了");
                for (int i = 0; i < 16 && sent < 100; i++) begin
                    book[sent] = 8'($random(seed));
                    m.wr8(THR, book[sent]);
                    sent++;
                end
            end
            m.wr8(IER, 8'h00);
            do m.rd8(LSR, v); while (!v[6]);                       // TEMT：最后一帧也走完了
            for (int i = 0; i < 100; i++)
                if (heard[i] !== book[i]) $fatal(1, "FAIL  uart16550：第 %0d 个字节，终端收到 %h，发的是 %h", i, heard[i], book[i]);
            if (n_heard != 100 || back_to_back < 93) $fatal(1, "FAIL  uart16550：收到 %0d 个，紧挨着的只有 %0d 对", n_heard, back_to_back);
        end
        $display("发送：两种波特率各 100 个字节，次序不乱，帧和帧紧挨着");

        // ── ③ 接收 ──
        set_div(2);
        m.wr8(FCR, 8'h87);                                         // 触发个数 8，清空
        m.wr8(IER, 8'h05);
        fork
            for (int i = 0; i < 8; i++) say(8'h41 + 8'(i), 1'b1);
            begin repeat (75 * 32) @(negedge clk); if (irq !== 1'b0) $fatal(1, "FAIL  uart16550：才来了 7 个，还不该中断"); end
        join
        wait_irq(200, "收够 8 个");
        expect8(IIR, 8'hc4, "收够触发个数");
        for (int i = 0; i < 8; i++) expect8(RBR, 8'h41 + 8'(i), "按次序读出来");
        expect8(IIR, 8'hc1, "读完就没有中断了");
        m.wr8(FCR, 8'h01); m.wr8(IER, 8'h03); say(8'h77, 1'b1);    // 收、发两个原因同时在：先报收，报过之后发的那个还在
        expect8(IIR, 8'hc4, "先报收到了"); expect8(RBR, 8'h77, "取走"); expect8(IIR, 8'hc2, "再报可以发了"); expect8(IIR, 8'hc1, "都报过了");
        m.wr8(FCR, 8'h87); m.wr8(IER, 8'h05);
        say(8'h7a, 1'b1);                                          // 只来一个：4 个字节的时间之后也要报
        repeat (30 * 32) @(negedge clk);
        if (irq !== 1'b0) $fatal(1, "FAIL  uart16550：超时中断来得太早");
        wait_irq(20 * 32, "只来了一个字节");
        expect8(IIR, 8'hcc, "原因是等太久了");
        expect8(RBR, 8'h7a, "那一个字节");
        expect8(IIR, 8'hc1, "读走之后");
        for (int i = 0; i < 18; i++) say(8'(i), 1'b1);             // 溢出：第 17、18 个没有地方放
        expect8(IIR, 8'hc6, "溢出是最要紧的原因");
        expect8(LSR, 8'h63, "LSR 说溢出过");
        expect8(LSR, 8'h61, "说过一次就不再说");
        for (int i = 0; i < 16; i++) expect8(RBR, 8'(i), "溢出的时候，先来的 16 个还在");
        expect8(LSR, 8'h60, "读空了");
        say(8'h55, 1'b1); say(8'h33, 1'b0); say(8'h66, 1'b1);      // 中间那帧没有停止位
        expect8(LSR, 8'he1, "FIFO 里有坏帧，但不是最老的那个");
        expect8(RBR, 8'h55, "好的先读走");
        expect8(LSR, 8'he9, "轮到坏帧了");
        expect8(RBR, 8'h33, "坏帧的内容");
        expect8(LSR, 8'h61, "后面的是好的");
        expect8(RBR, 8'h66, "最后一个");
        rx = 1'b0; repeat (12 * 32) @(negedge clk); rx = 1'b1; repeat (64) @(negedge clk);
        expect8(LSR, 8'hf9, "break");
        expect8(RBR, 8'h00, "break 带来一个 0");
        m.wr8(LCR, 8'h43); repeat (4) @(negedge clk);
        if (tx !== 1'b0) $fatal(1, "FAIL  uart16550：LCR 第 6 位应当把线拉低");
        m.wr8(LCR, 8'h03);
        // DLAB = 1 的时候读 0 号，读的是分频系数，不许动 FIFO
        say(8'h99, 1'b1);
        m.wr8(LCR, 8'h83); expect8(DLL, 8'h02, "DLL"); m.wr8(LCR, 8'h03);
        expect8(RBR, 8'h99, "读过 DLL 之后，字节还在");
        $display("PASS  uart16550：%0d 次总线访问", m.count);
        $finish;
    end

    initial begin
        #60_000_000;
        $fatal(1, "FAIL  uart16550：等太久了");
    end
endmodule
