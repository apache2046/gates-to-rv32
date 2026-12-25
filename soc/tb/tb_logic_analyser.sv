// 逻辑分析仪的测试台。探头的高 20 位是周期计数，每个样本自己带着时间：读回来的每一个都知道它该是什么。
// 低 12 位随机，触发条件看它们。深度取 64，跑得快，绕圈也绕得多
`timescale 1ns/1ps
module tb_logic_analyser;
    logic        clk = 1'b0, rst = 1'b1;
    logic        psel, penable, pwrite, pready, pslverr;
    logic [31:0] paddr, pwdata, prdata, probe;
    logic [3:0]  pstrb;
    always #5 clk = ~clk;
    apb_master m (.*);
    logic_analyser #(.AW(6)) dut (.*);

    localparam logic [31:0] CTRL = 32'h0, MASK = 32'h4, VALUE = 32'h8, EDGE = 32'hc, POST = 32'h10, DIV = 32'h14, INDEX = 32'h18, DATA = 32'h1c, COUNT = 32'h20, TRIG = 32'h24;
    // 每个周期探头上是什么，记一份账。随机的位变得慢一些，免得条件一上来就满足
    logic [31:0] hist [1 << 20];
    int          now = 0;
    logic [11:0] r = 12'd0;
    int          seed = 3;
    assign probe = {20'(now), r};
    always @(posedge clk) hist[now] <= probe;
    always @(negedge clk) begin
        now++;
        if ($unsigned($random(seed)) % 4 == 0) r = r ^ (12'd1 << ($unsigned($random(seed)) % 12));
    end

    // $random 是有符号的，直接拉宽会把高位填成 1
    function automatic logic [31:0] low12();
        return {20'd0, 12'($random(seed))};
    endfunction
    function automatic logic match(input int t, input int step, input logic [31:0] mk, input logic [31:0] v, input logic [31:0] e);
        return ((hist[t] ^ v) & mk) == 0 && ((hist[t] ^ hist[t - step]) & e) == e;
    endfunction

    logic [31:0] got, mk, v, e;
    int          post, step, count, trig, first, t, old, start, full = 0, partial = 0, together = 0;
    logic        both;
    task automatic fail(input string what);
        $fatal(1, "FAIL  logic_analyser：第 %0d ns，%s（MASK %h VALUE %h EDGE %h POST %0d DIV %0d）", $time, what, mk, v, e, post, step - 1);
    endtask

    task automatic shot(input logic force_it);
        m.wr(MASK, mk); m.wr(VALUE, v); m.wr(EDGE, e); m.wr(POST, 32'(post)); m.wr(DIV, 32'(step - 1));
        start = now;
        both = force_it && ($random(seed) & 1);
        m.wr(CTRL, both ? 32'd3 : 32'd1);                       // 3：开始和触发写在一起，第一个样本就算触发
        if (force_it && !both) begin
            repeat (int'($unsigned($random(seed)) % 200)) @(negedge clk);
            m.wr(CTRL, 32'd2);
        end
        together += int'(both);
        do m.rd(CTRL, got); while (!got[2] && now < start + 20000);
        if (!got[2]) fail("两万个周期还没有记完");
        if (got[1:0] !== 2'b10) fail("记完以后状态不对");
        m.rd(COUNT, got); count = int'(got);
        m.rd(TRIG, got);  trig = int'(got);
        if (count == 64) full++; else partial++;
        if (count < 1 || count > 64 || (trig != count - post && count < 64) || (count == 64 && trig != 64 - post)) fail($sformatf("个数 %0d、触发位置 %0d 不对", count, trig));
        if ($random(seed) & 1) m.wr(INDEX, 32'd0);
        for (int i = 0; i < count; i++) begin
            m.rd(DATA, got);
            t = int'(got[31:12]);
            if (i == 0) first = t;
            if (t != first + i * step) fail($sformatf("第 %0d 个样本的时间是 %0d，应当是 %0d", i, t, first + i * step));
            if (got !== hist[t]) fail($sformatf("第 %0d 个样本是 %h，当时是 %h", i, got, hist[t]));
        end
        // 触发的那一个必须满足条件，而且在它之前、记在 RAM 里的样本都不满足（第一个不算，它没有上一个）
        t = first + trig * step;
        if (!force_it) begin
            if (!match(t, step, mk, v, e)) fail("触发的那一个不满足条件");
            for (int i = (count == 64) ? 0 : 1; i < trig; i++)
                if (match(first + i * step, step, mk, v, e)) fail($sformatf("第 %0d 个样本就满足条件了，却没有触发", i));
        end
        if (both && trig != 0) fail("开始和触发写在一起，触发的应当是第 0 个");
        // 随便挑一个再读一遍
        old = int'($unsigned($random(seed)) % count);
        m.wr(INDEX, 32'(old)); m.rd(DATA, got);
        if (got !== hist[first + old * step]) fail("用 INDEX 指定的样本不对");
    endtask

    initial begin
        repeat (4) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        // 探头每次只变一位，所以每个周期都采的时候，最多要求一位跳变；要求两位一起变，就得隔几个周期采一次
        for (int n = 0; n < 200; n++) begin
            m.gap = int'($unsigned($random(seed)) % 4);
            mk    = low12() & low12() & low12();
            v     = low12() & mk;
            case (n % 4)
                0:       begin e = 32'd0;                                              step = 1; end
                1, 2:    begin e = 32'(12'd1 << ($unsigned($random(seed)) % 12));      step = 1 + int'($unsigned($random(seed)) % 3); end
                default: begin e = 32'(12'b11 << ($unsigned($random(seed)) % 11)); mk = e; v = low12() & mk; step = 9 + int'($unsigned($random(seed)) % 5); end
            endcase
            post = 1 + int'($unsigned($random(seed)) % 64);
            shot(1'b0);
        end
        repeat (40) begin                                       // 不等条件，手动触发：这时候多半还没有记满
            mk   = 32'hfff; v = 32'hfff; e = 32'hfff; step = 1;
            post = 1 + int'($unsigned($random(seed)) % 30);
            shot(1'b1);
        end
        if (full < 20 || partial < 20 || together < 10) $fatal(1, "FAIL  logic_analyser：记满 %0d 次、没记满 %0d 次，有一种太少，没有考到", full, partial);
        $display("PASS  logic_analyser：240 次，每个样本都对过；记满 %0d 次，没记满 %0d 次", full, partial);
        $finish;
    end
    initial begin
        #10_000_000;
        $fatal(1, "FAIL  logic_analyser：等太久了");
    end
endmodule
