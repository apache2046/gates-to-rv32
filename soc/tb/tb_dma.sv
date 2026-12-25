// dma 的测试台：DMA 和一个“处理器”（mbus_master）经过 crossbar 抢同一块 RAM，RAM 前面站着一个慢性子。
// 每做完一件事，整块 RAM 和模型逐字核对：该搬的都到了，不该动的一个字也没有动。
//   ① 量一量：对齐、差一个字、填充各要多少个周期   ② 随机：单个的、成串的描述符，夹着故意给错的地址
`timescale 1ns/1ps
module tb_dma;
    localparam int WORDS = 4096;                        // 16 KiB：前 12 KiB 归 DMA，后 4 KiB 归“处理器”
    localparam logic [31:0] RAM = 32'h8000_0000;
    logic           clk = 1'b0, rst = 1'b1;
    logic           psel, penable, pwrite, pready, pslverr, irq;
    logic [31:0]    paddr, pwdata, prdata;
    logic [3:0]     pstrb;
    mbus_pkg::req_t m_req, c_req, s_req, r_req;
    mbus_pkg::rsp_t m_rsp, c_rsp, s_rsp, r_rsp;
    always #5 clk = ~clk;

    apb_master  m (.*);
    dma dut (.*);
    mbus_watch  #(.NAME("DMA")) watch (.clk, .rst, .req(m_req), .rsp(m_rsp));
    mbus_master #(.NAME("处理器"), .SEED(4)) cpu (.clk, .rst, .req(c_req), .rsp(c_rsp));
    mbus_xbar #(.NM(2), .NS(1), .BASE(RAM), .MASK(32'hffff_c000)) u_xbar (
        .clk, .rst, .m_req({c_req, m_req}), .m_rsp({c_rsp, m_rsp}), .s_req(s_req), .s_rsp(s_rsp)
    );
    logic lazy = 1'b0;
    mbus_lazy #(.PCT(40), .SEED(8)) z (.clk, .rst, .on(lazy), .up_req(s_req), .up_rsp(s_rsp), .dn_req(r_req), .dn_rsp(r_rsp));
    mbus_ram  #(.WORDS(WORDS)) ram (.clk, .rst, .req(r_req), .rsp(r_rsp));

    localparam logic [31:0] SRC = 32'h00, DST = 32'h04, LEN = 32'h08, NEXT = 32'h0c, CTRL = 32'h10, STATUS = 32'h14, FILL = 32'h8000_0000;
    logic [31:0] book [0:WORDS-1], got;
    int          seed = 77, t0, took, cyc = 0;
    always @(posedge clk) cyc <= cyc + 1;

    function automatic int dice(input int n);
        dice = int'($unsigned($random(seed)) % n);
    endfunction
    task automatic wait_done(input logic want_err, input string what);
        do begin
            repeat (dice(6)) @(negedge clk);
            m.rd(STATUS, got);
        end while (got[0]);
        if (got[2:1] !== {want_err, 1'b1}) $fatal(1, "FAIL  dma：%0d ns，%s：STATUS = %b，应当是 %b", $time, what, got[2:0], {want_err, 2'b10});
        m.wr(STATUS, 32'd6); m.rd(STATUS, got);
        if (got !== 32'd0) $fatal(1, "FAIL  dma：STATUS 清不掉，还是 %h", got);
    endtask
    task automatic compare(input string what);
        for (int i = 0; i < 3072; i++)
            if (ram.mem[i] !== book[i]) $fatal(1, "FAIL  dma：%0d ns，%s：地址 %h 上是 %h，应当是 %h", $time, what, RAM + 32'(4 * i), ram.mem[i], book[i]);
    endtask
    // 模型：照描述符改账本。单位都是字
    task automatic model(input int s, input int d, input int n, input logic f, input logic [31:0] v);
        for (int i = 0; i < n; i++) book[d+i] = f ? v : book[s+i];
    endtask
    task automatic start(input logic [31:0] s, input logic [31:0] d, input logic [31:0] l, input logic [31:0] nx, input logic ie);
        m.wr(SRC, s); m.wr(DST, d); m.wr(LEN, l); m.wr(NEXT, nx); m.wr(CTRL, {30'd0, ie, 1'b1});
    endtask
    task automatic timed(input logic [31:0] s, input logic [31:0] d, input logic [31:0] l, input string what);
        start(s, d, l, 32'd0, 1'b1);
        t0 = cyc;
        while (irq !== 1'b1) @(negedge clk);
        took = cyc - t0;
        $display("%s：%0d 个周期", what, took);
        wait_done(1'b0, what);
    endtask

    int s, d, n, links, at, prev, bad;
    logic f;
    logic [31:0] v;
    initial begin
        $dumpfile("build/dma.vcd");
        $dumpvars(0, tb_dma);
        for (int i = 0; i < WORDS; i++) begin ram.mem[i] = $random(seed); book[i] = ram.mem[i]; end
        repeat (4) @(posedge clk);
        @(negedge clk) rst = 1'b0;

        // ── ① 波形用：24 个字，拆成 16 + 8 ──
        start(RAM, RAM + 32'h400, 32'd96, 32'd0, 1'b1);
        while (irq !== 1'b1) @(negedge clk);
        model(0, 256, 24, 1'b0, 0); wait_done(1'b0, "24 个字"); compare("24 个字");
        timed(RAM, RAM + 32'h800, 32'd1024, "搬 256 个字，两头对齐");                    model(0, 512, 256, 1'b0, 0);
        timed(RAM, RAM + 32'h804, 32'd1024, "搬 256 个字，两头差一个字");                model(0, 513, 256, 1'b0, 0);
        if ($test$plusargs("align") && took > 800)       // 练习 align：不对齐也不许慢
            $fatal(1, "FAIL  dma：两头差一个字，还是要 %0d 个周期，应当不超过 800 个", took);
        timed(32'h1234_5678, RAM + 32'h800, 32'd1024 | FILL, "填 256 个字");             model(0, 512, 256, 1'b1, 32'h1234_5678);
        compare("量时间的几次");
        if (!$test$plusargs("wave")) $dumpoff;

        // ── ② 随机。描述符放在账本的 2816 – 3071 号字里，数据在它前面 ──
        lazy = 1'b1; cpu.stall = 30; cpu.messy = 1'b1; cpu.win[0] = RAM + 32'h3000;
        fork
            cpu.traffic(1500);
            begin
                m.gap = 4;
                repeat (250) begin
                    links = 1 + dice(4);
                    bad   = dice(12) == 0 ? dice(links) : -1;       // 第几个描述符故意给错
                    for (int k = 0; k < links; k++) begin
                        f = dice(4) == 0; v = $random(seed);
                        n = dice(3) == 0 ? 1 + dice(100) : 16 * (1 + dice(5));
                        s = dice(2) ? 16 * dice(80) : dice(1300);   // 源在 0 – 1407，目的在 1408 – 2815，不重叠
                        d = 1408 + (dice(2) ? 16 * dice(80) : dice(1300));
                        at = 2816 + 4 * (dice(8) * 8 + k);          // 描述符 16 字节对齐
                        book[at]   = f ? v : RAM + 32'(4 * s);
                        book[at+1] = RAM + 32'(4 * d);
                        book[at+2] = {f, 31'(4 * n)};
                        book[at+3] = 32'd0;
                        if (k == bad) begin
                            case (dice(3))
                                0: book[at] = f ? v : 32'h4000_0000 + 32'(4 * s);          // 没有人认领的地址
                                1: book[at+1] = 32'h4000_0000;
                                2: book[at+1] = book[at+1] + 32'd2;                        // 没有对齐
                            endcase
                            if (f && book[at+1] == RAM + 32'(4 * d)) book[at+1] = 32'h4000_0000;
                        end
                        for (int i = 0; i < 4; i++) ram.mem[at+i] = book[at+i];
                        if (k == 0) t0 = at;
                        else begin book[prev+3] = RAM + 32'(4 * at); ram.mem[prev+3] = book[prev+3]; end      // 上一个的 NEXT 指过来
                        prev = at;
                        if (bad < 0 || k < bad) model(s, d, n, f, v);
                    end
                    m.wr(LEN, 32'd0); m.wr(NEXT, RAM + 32'(4 * t0)); m.wr(CTRL, 32'd1);
                    wait_done(bad >= 0, "一串描述符");
                    compare("一串描述符");
                end
            end
        join
        // 描述符自己在一个不存在的地址上
        start(0, 0, 0, 32'h4000_0000, 1'b0); wait_done(1'b1, "取描述符出错");
        start(0, 0, 0, 0, 1'b0); wait_done(1'b0, "什么也不做");
        $display("PASS  dma：250 串描述符，每次都核对整块 RAM；同时“处理器”做了 %0d 次访问", cpu.count);
        $finish;
    end
    initial begin
        #100_000_000;
        $fatal(1, "FAIL  dma：等太久了");
    end
endmodule
