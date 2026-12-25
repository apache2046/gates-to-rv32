// jtag_tap、jtag_dtm、dmi_cdc 一起考。对面是一个假的 Debug Module：128 个寄存器，谁来读写都记一笔账。
//   1. 数得清：TAP 的 32 条路每条都走过，状态和标准里的图一样；IDCODE、dtmcs、BYPASS 对不对
//   2. tck 停：一次写刚发完，tck 就不动了，clk 这边也要把它做完
//   3. 不丢、不重：tck 从比 clk 慢 20 倍到快 3 倍，忽长忽短，走走停停；调试器认为做了的，对面恰好做了一次，次序也对
//   4. 数据稳：对面来取的那一刻，地址和数据至少已经有一个 clk 周期没有动过
`timescale 1ns/1ps
module tb_dtm;
    logic clk = 1'b0, rst = 1'b1;
    always #5 clk = ~clk;

    logic tck, tms, tdi, tdo;
    jtag_host h (.*);

    logic        start, write, busy;
    logic [6:0]  addr, last_addr;
    logic [31:0] wdata, rdata;
    jtag_dtm u_dtm (.tck, .tms, .tdi, .tdo, .start, .write, .addr, .wdata, .busy, .last_addr, .rdata);

    logic        dmi_valid, dmi_write;
    logic [6:0]  dmi_addr;
    logic [31:0] dmi_wdata, dmi_rdata;
    dmi_cdc u_cdc (.tck, .start, .write, .addr, .wdata, .busy, .last_addr, .rdata,
                   .clk, .rst, .dmi_valid, .dmi_write, .dmi_addr, .dmi_wdata, .dmi_rdata);

    // 另外接一份过桥，谁也不去用它：上电时 req 碰巧是 1，tck 一个沿也没有来过。复位过后，clk 那边不许凭空多做一次
    logic idle_valid;
    dmi_cdc u_idle (.tck(1'b0), .start(1'b0), .write(1'b0), .addr(7'd0), .wdata(32'd0), .busy(), .last_addr(), .rdata(),
                    .clk, .rst, .dmi_valid(idle_valid), .dmi_write(), .dmi_addr(), .dmi_wdata(), .dmi_rdata(32'd0));
    initial u_idle.req = 1'b1;
    always @(posedge clk)
        if (!rst && idle_valid === 1'b1) $fatal(1, "FAIL  %0t：上电时 req 是 1，调试器什么也没有做，复位过后对面却凭空做了一次", $realtime);

    // ───────────────────────── 假的 Debug Module ─────────────────────────
    logic [31:0] regs [0:127];
    int          done = 0;                                  // 对面做过几次
    logic [39:0] log_ [0:4095];                             // 每一次做了什么：{写, 地址, 数据}
    assign dmi_rdata = regs[dmi_addr];
    always @(posedge clk)
        if (dmi_valid) begin
            log_[done % 4096] <= {dmi_write, dmi_addr, dmi_write ? dmi_wdata : 32'd0};
            done              <= done + 1;
            if (dmi_write) regs[dmi_addr] <= dmi_wdata;
        end

    // 数据稳不稳：过同步器的只有 req，其余的线必须早就摆好了。dmi_valid 升起来的那个沿，就是 clk 这边来取的时刻
    realtime laid = 0;
    always @(posedge tck) if (start) laid = $realtime;
    always @(posedge dmi_valid)
        if ($realtime - laid < 10.0) $fatal(1, "FAIL  %0t：clk 这边来取的时候，数据摆好才 %0.2f ns", $realtime, $realtime - laid);

    // ───────────────────────── TAP：和标准里的图对照 ─────────────────────────
    // 每个状态写成 {列, 行}：列 0 = 两个休息的状态，1 = DR，2 = IR；行从 Select 往下数。
    // 这样写，IR 那一列就是 DR 那一列换个列号；和 jtag_tap.sv 里一条一条列出来的写法互相独立
    logic [1:0] col = 2'd0;
    logic [2:0] row = 3'd0;                                 // 列 0：0 = Test-Logic-Reset，1 = Run-Test/Idle
    logic       known = 1'b0;                               // 刚开始不知道芯片在哪个状态，走满 5 个 1 才知道
    int         ones = 0, paths = 0;
    logic [1:0] went [0:31];                                // 每条路走过没有
    initial for (int i = 0; i < 32; i++) went[i] = 2'd0;

    function automatic logic [4:0] next(input logic [1:0] c, input logic [2:0] r, input logic m);
        if (c == 2'd0)      next = r == 3'd0 ? (m ? {2'd0, 3'd0} : {2'd0, 3'd1}) : (m ? {2'd1, 3'd0} : {2'd0, 3'd1});
        else case (r)
            3'd0:    next = !m ? {c, 3'd1} : c == 2'd1 ? {2'd2, 3'd0} : {2'd0, 3'd0};          // Select
            3'd1:    next = m ? {c, 3'd3} : {c, 3'd2};                                          // Capture
            3'd2:    next = m ? {c, 3'd3} : {c, 3'd2};                                          // Shift
            3'd3:    next = m ? {c, 3'd6} : {c, 3'd4};                                          // Exit1
            3'd4:    next = m ? {c, 3'd5} : {c, 3'd4};                                          // Pause
            3'd5:    next = m ? {c, 3'd6} : {c, 3'd2};                                          // Exit2
            default: next = m ? {2'd1, 3'd0} : {2'd0, 3'd1};                                    // Update
        endcase
    endfunction
    function automatic logic [3:0] number(input logic [1:0] c, input logic [2:0] r);           // 换算成 jtag_tap.sv 里的编号
        number = c == 2'd0 ? 4'(r) : c == 2'd1 ? 4'd2 + 4'(r) : 4'd9 + 4'(r);
    endfunction

    always @(posedge tck) begin
        if (known && u_dtm.u_tap.state !== number(col, row))
            $fatal(1, "FAIL  %0t：TAP 在状态 %0d，按标准应当在 %0d", $realtime, u_dtm.u_tap.state, number(col, row));
        if (known && went[{number(col, row), tms}] == 2'd0) begin
            went[{number(col, row), tms}] = 2'd1;
            paths = paths + 1;
        end
        ones = tms ? ones + 1 : 0;
        if (ones >= 5) begin
            known = 1'b1;
            {col, row} = 5'd0;
        end else {col, row} = next(col, row, tms);
    end
    // tdo 只许在 tck 的下降沿变
    always @(tdo) if (known && tck !== 1'b0) $fatal(1, "FAIL  %0t：tdo 在 tck 为高的时候变了", $realtime);

    // ───────────────────────── 考试 ─────────────────────────
    localparam logic [1:0] NOP = 2'd0, READ = 2'd1, WRITE = 2'd2;
    logic [31:0] model [0:127];                             // 按次序一条一条做，寄存器应当是什么
    logic [39:0] want  [0:4095];                            // 应当做过的每一次
    int          asked, early, k0;
    logic        was_read;                                  // 上一次真的开始了的是不是读，读的是谁
    logic [31:0] should;

    task automatic expect32(input string what, input logic [31:0] is, input logic [31:0] ought);
        if (is !== ought) $fatal(1, "FAIL  %0t：%s 是 %h，应当是 %h", $realtime, what, is, ought);
    endtask

    // n 趟随机的读写，两趟之间在 Run-Test/Idle 里多待几个 tck：随机，least 到 most 个
    task automatic traffic(input int n, input int least, input int most);
        logic [1:0]  op;
        logic [6:0]  a;
        logic [31:0] d;
        for (int i = 0; i < n; i++) begin
            op = 2'($unsigned($random(h.seed)) % 3);
            a  = 7'($random(h.seed));
            d  = $random(h.seed);
            h.dmi(op, a, d);
            if (h.stat == 2'd3) begin                       // 来早了：这一趟不算。清掉，再走
                early++;
                h.dmi(WRITE, 7'h7f, 32'hdead_beef);         // 没清之前，又来一次写：也必须作废
                if (h.stat != 2'd3) $fatal(1, "FAIL  %0t：“太早了”没有粘住", $realtime);
                h.ir(5'h10);
                h.scan(1'b0, 32, 64'h1_0000);
                if (h.got[11:10] != 2'd3) $fatal(1, "FAIL  dtmcs 里看不到出过错");
                h.ir(5'h11);
                was_read = 1'b0;                            // 那一次的结果不要了
            end else begin
                if (h.stat != 2'd0) $fatal(1, "FAIL  %0t：status 是 %0d", $realtime, h.stat);
                if (was_read) expect32("读到的", h.data, should);
                was_read = op == READ;
                should   = model[a];
                if (op != NOP) begin
                    want[asked % 4096] = {op == WRITE, a, op == WRITE ? d : 32'd0};
                    asked++;
                end
                if (op == WRITE) model[a] = d;
            end
            h.idle(h.between(least, most));
        end
    endtask

    task automatic settle();                                // 等两边都做完，再对账
        #3000;
        if (done - k0 != asked) $fatal(1, "FAIL  调试器认为做了 %0d 次，对面做了 %0d 次", asked, done - k0);
        for (int i = 0; i < asked; i++)
            if (log_[(k0 + i) % 4096] !== want[i]) $fatal(1, "FAIL  第 %0d 次应当是 %h，对面做的是 %h", i, want[i], log_[(k0 + i) % 4096]);
        k0    = done;
        asked = 0;
    endtask

    logic [31:0] r;
    initial begin
        $dumpfile("build/dtm.vcd");
        $dumpvars(0, tb_dtm);
        // tck 这边没有复位线。上电时每只触发器是 0 还是 1，谁也说不准：掷硬币（+seed=N 换一次）
        if (!$value$plusargs("seed=%d", h.seed)) h.seed = 1;
        u_dtm.u_tap.state = 4'($random(h.seed));
        u_dtm.u_tap.ir    = 5'($random(h.seed));
        u_dtm.stat        = 2'($random(h.seed));
        u_cdc.req         = 1'($random(h.seed));
        for (int i = 0; i < 128; i++) begin
            r = $random;
            regs[i]  = r;
            model[i] = r;
        end
        asked = 0; early = 0; k0 = 0; was_read = 1'b0;
        repeat (4) @(posedge clk);
        #3 rst = 1'b0;

        // ── 1. 慢慢来：看波形用的也是这一段 ──
        h.reset();
        h.scan(1'b0, 32, 64'd0);
        expect32("IDCODE", h.got[31:0], 32'h1003_2001);
        h.ir(5'h11);
        if (h.got[1:0] != 2'b01) $fatal(1, "FAIL  指令寄存器移出来的最低两位应当是 01");
        h.dmi(WRITE, 7'h10, 32'h8000_0001);
        h.idle(1);                                          // dtmcs 里建议的：多待一个 tck
        h.dmi(READ, 7'h10, 32'd0);
        h.idle(1);
        h.dmi(NOP, 7'd0, 32'd0);
        expect32("写进去再读回来", h.data, 32'h8000_0001);
        model[7'h10] = 32'h8000_0001;
        h.ir(5'h10);
        h.scan(1'b0, 32, 64'd0);
        expect32("dtmcs", h.got[31:0], 32'h0000_2071);
        h.ir(5'h05);                                        // 没有这个编号：应当当作 BYPASS，进去的晚一位出来
        h.scan(1'b0, 16, 64'habcd);
        expect32("BYPASS", h.got[31:0], 32'h579a);
        k0 = done;

        // ── 2. tck 一写完就停 ──
        h.ir(5'h11);
        h.lo = 1000; h.hi = 1000;                           // tck 走得很快：一写完，clk 这边连一个沿都还没有来
        h.dmi(WRITE, 7'h22, 32'h1234_5678);
        #200;
        if (regs[7'h22] !== 32'h1234_5678) $fatal(1, "FAIL  tck 停在 Update-DR 之后，这次写就再也没有做");
        model[7'h22] = 32'h1234_5678;
        k0 = done;

        // ── 3. 乱走：先把 32 条路走全，再回来 ──
        $dumpoff;                                           // 波形只留前面这一段，后面的又长又乱
        h.lo = 2000; h.hi = 9000;
        h.ir(5'h1f);                                        // 选 BYPASS：乱走的时候不会碰到 dmi
        for (int i = 0; i < 20000 && paths != 32; i++) begin
            h.step($random(h.seed) % 5 < 2, 1'b0);
            if (u_dtm.u_tap.state == 4'd0) begin            // 掉回复位了：在原地转一圈，重新选 BYPASS
                h.step(1'b1, 1'b0);
                h.step(1'b0, 1'b0);
                h.ir(5'h1f);
            end
        end
        h.reset();
        if (paths != 32) $fatal(1, "FAIL  TAP 的 32 条路只走过 %0d 条", paths);
        h.ir(5'h11);
        was_read = 1'b0;
        settle();

        // ── 4. 随机读写：一路换着速度来 ──
        h.lo = 50000; h.hi = 100000;              traffic(150, 0, 0);   settle();       // tck 很慢
        h.lo = 14000; h.hi = 15000;               traffic(500, 1, 1);   settle();       // tck 是 clk 的三分之一，照 dtmcs 说的多待 1 个
        if (early != 0) $fatal(1, "FAIL  tck 不超过 clk 的三分之一，又照 dtmcs 说的多待了 1 个，却嫌早 %0d 次", early);
        h.lo = 4000;  h.hi = 30000;  h.pause = 1; traffic(500, 0, 2);   settle();       // 忽长忽短，走走停停
        h.lo = 4900;  h.hi = 5100;   h.pause = 0; traffic(500, 0, 6);   settle();       // 和 clk 差不多快
        h.lo = 1000;  h.hi = 1700;                traffic(1500, 0, 40); settle();       // 比 clk 快 3 倍多：有的来早了，有的正好踩在点上
        if (early == 0) $fatal(1, "FAIL  tck 这么快，居然一次也没有嫌早");
        $display("PASS  dtm：TAP 的 32 条路都走过；对面做了 %0d 次读写，和调试器认为的一一对上；嫌早 %0d 次", done, early);
        $finish;
    end

    initial begin
        #400_000_000;
        $fatal(1, "FAIL  dtm：等太久了");
    end
endmodule
