// 矩阵加速器的测试台：按 golden.py 出的考卷一件一件地做。中断线举起来的那一刻，就把整片内存和标准答案逐字核对。
// 比整片内存，而不只是比结果：写到了不该写的地方，也算错。当场就比，不等一等：还没写完就说做完了，也算错。
//   +jobs=build/jobs.hex   考卷        +lazy   总线上随机停顿        +show   打印每件活的周期账
`timescale 1ns/1ps
module tb_accel;
    parameter int N       = 8;
    parameter int LATENCY = 1;                     // RAM 的第一拍要等几个周期
    localparam int WORDS  = 16384;

    logic        clk = 1'b0, rst = 1'b1, irq;
    logic        psel, penable, pwrite, pready, pslverr;
    logic [31:0] paddr, pwdata, prdata;
    logic [3:0]  pstrb;
    always #5 clk = ~clk;

    mbus_pkg::req_t m_req, s_req, r_req;
    mbus_pkg::rsp_t m_rsp, s_rsp, r_rsp;
    logic lazy = 1'b0;
    apb_master m (.*);
    accel #(.N(N)) dut (.*);
    mbus_watch #(.NAME("加速器"))         u_watch (.clk, .rst, .req(m_req), .rsp(m_rsp));
    mbus_lazy  #(.PCT(40))                u_lazy  (.clk, .rst, .on(lazy), .up_req(m_req), .up_rsp(m_rsp), .dn_req(s_req), .dn_rsp(s_rsp));
    // 只有 0x8000_0000 起的 64 KiB 有内存，别的地址由 crossbar 回答出错
    mbus_xbar #(.NM(1), .NS(1), .BASE(32'h8000_0000), .MASK(32'hffff_0000)) u_xbar (
        .clk, .rst, .m_req(s_req), .m_rsp(s_rsp), .s_req(r_req), .s_rsp(r_rsp));
    mbus_ram #(.WORDS(WORDS), .LATENCY(LATENCY)) u_ram (.clk, .rst, .req(r_req), .rsp(r_rsp));

    localparam logic [31:0] CTRL = 32'h00, STATUS = 32'h04, X = 32'h08, W = 32'h0c, OUT = 32'h10, STRIDE = 32'h14,
                            K = 32'h18, M = 32'h1c, P = 32'h20, SLOTS = 32'h24, SHAPE = 32'h2c, COUNTS = 32'h40;

    logic [31:0] gold [0:WORDS-1];                 // 内存应当是什么样子
    logic [31:0] v, n, ctrl, macs, status, cyc, stp, win, wou;
    logic        show;
    string       file;
    int          paper, count = 0, total = 0;

    task automatic next(output logic [31:0] value);                    // 考卷里的下一个数；没有了就是全 1
        if ($fscanf(paper, "%h", value) != 1) value = 32'hffff_ffff;
    endtask
    task automatic change(input logic [31:0] how_many);                // 一串改动：第几个字，新的值
        logic [31:0] at, value;
        repeat (how_many) begin next(at); next(value); gold[at] = value; end
    endtask
    task automatic compare(input string what);
        for (int i = 0; i < WORDS; i++)
            if (u_ram.mem[i] !== gold[i])
                $fatal(1, "FAIL  accel：%s，内存里 0x%h 那个字是 %h，应当是 %h", what, 32'h8000_0000 + 4 * i, u_ram.mem[i], gold[i]);
    endtask
    task automatic wait_irq(input int limit);
        for (int t = 0; irq !== 1'b1; t++) begin
            @(negedge clk);
            if (t > limit) $fatal(1, "FAIL  accel：第 %0d 件活做了 %0d 个周期还没有做完", count, limit);
        end
    endtask

    initial begin
        if (!$value$plusargs("jobs=%s", file)) file = "build/jobs.hex";
        lazy = $test$plusargs("lazy");
        show = $test$plusargs("show");
        $dumpfile("build/accel.vcd");
        $dumpvars(0, tb_accel.clk, tb_accel.dut, tb_accel.irq);
        paper = $fopen(file, "r");
        if (paper == 0) $fatal(1, "FAIL  accel：打不开 %s", file);
        for (int i = 0; i < WORDS; i++) next(gold[i]);
        repeat (3) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        m.gap = lazy ? 3 : 0;
        m.rd(SHAPE, v);
        if (v !== {16'd512, 16'(N)}) $fatal(1, "FAIL  accel：SHAPE 读到 %h", v);

        next(n);
        while (n !== 32'hffff_ffff) begin
            count++;
            change(n);                             // 操作数
            for (int i = 0; i < WORDS; i++) u_ram.mem[i] = gold[i];
            for (int r = 0; r < 9; r++) begin next(v); m.wr(X + 32'(4 * r), v); end
            next(ctrl); next(macs); next(n);
            change(n);                             // 结果
            m.wr(CTRL, ctrl);
            wait_irq(3000000);
            compare($sformatf("第 %0d 件活说做完了", count));
            m.rd(STATUS, status);
            if (status[2:0] !== 3'b010) $fatal(1, "FAIL  accel：第 %0d 件活，STATUS 是 %b", count, status[2:0]);
            m.wr(STATUS, 32'd2);
            if (irq !== 1'b0) $fatal(1, "FAIL  accel：DONE 清掉了，中断线还举着");
            m.rd(COUNTS, cyc); m.rd(COUNTS + 4, stp); m.rd(COUNTS + 8, win); m.rd(COUNTS + 12, wou);
            total += cyc;
            if (show)
                $display("%0d 个乘加，%0d 个周期，平均每个周期 %0.1f 个（满分 %0d）；送数 %0d，等数据 %0d，等结果送走 %0d，收尾 %0d",
                         macs, cyc, real'(macs) / real'(cyc), N * N, stp, win, wou, cyc - stp - win - wou);
            next(n);
        end

        // ── 不合规矩的设置：不开工，报错 ──
        for (int k = 0; k < 9; k++) begin
            m.wr(X, 32'h8000_0000); m.wr(W, 32'h8000_0000); m.wr(OUT, 32'h8000_0000); m.wr(STRIDE, 32'd64);
            m.wr(K, 32'd4); m.wr(M, 32'd1); m.wr(P, 32'd1); m.wr(SLOTS, 32'h0101);
            case (k)
                0: m.wr(K, 32'd6);                 // 不是 4 的倍数
                1: m.wr(K, 32'd2048);              // 加上偏置，一行就放不进缓冲了
                2: m.wr(M, 32'd0);                 // 没有权重
                3: m.wr(P, 32'd0);                 // 没有输入
                4: m.wr(X, 32'h8000_0002);         // 起点没有对齐
                5: m.wr(OUT, 32'h8000_0004);       // RAW 时，结果要对齐到 4N 个字节
                6: m.wr(SLOTS, 32'h0100);          // 权重的缓冲当 0 组用
                7: begin m.wr(K, 32'd1024); m.wr(SLOTS, 32'h0102); end     // 两组权重要 514 个字，缓冲只有 512
                8: begin m.wr(K, 32'd1024); m.wr(SLOTS, 32'h0301); end     // 三组输入要 768 个字
            endcase
            m.wr(CTRL, 32'd7);
            m.rd(STATUS, status);
            if (status[2:0] !== 3'b110 || !irq) $fatal(1, "FAIL  accel：第 %0d 种坏设置，STATUS 是 %b", k, status[2:0]);
            m.wr(STATUS, 32'd6);
        end
        compare("坏设置之后");

        // ── 总线报错：照样走完，说一声 ──
        for (int k = 0; k < 3; k++) begin
            m.wr(X, 32'h8000_0000); m.wr(W, 32'h8000_0000); m.wr(OUT, 32'h8000_ff00); m.wr(STRIDE, 32'd64);
            m.wr(K, 32'd16); m.wr(M, N); m.wr(P, 32'd1); m.wr(SLOTS, 32'h0202);
            m.wr(k == 0 ? X : k == 1 ? W : OUT, 32'h9000_0000);        // 轮流指到没有内存的地方
            m.wr(CTRL, 32'd3);
            wait_irq(100000);
            m.rd(STATUS, status);
            if (status[2:0] !== 3'b110) $fatal(1, "FAIL  accel：总线报错（%0d）之后，STATUS 是 %b", k, status[2:0]);
            m.wr(STATUS, 32'd6);
        end
        $display("PASS  accel：N = %0d，%0d 件活，%0d 个周期，每次整片内存都和标准答案一致", N, count, total);
        $finish;
    end
endmodule
