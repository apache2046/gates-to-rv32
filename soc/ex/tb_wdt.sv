// 看门狗的测试台：旁边放一个行为模型，每个周期核对 bite 和计数器；软件随机地喂、喂错、想关掉它、想改 LOAD
`timescale 1ns/1ps
module tb_wdt;
    logic        clk = 1'b0, rst = 1'b1;
    logic        psel, penable, pwrite, pready, pslverr, bite;
    logic [31:0] paddr, pwdata, prdata;
    logic [3:0]  pstrb;
    always #5 clk = ~clk;
    apb_master m (.*);
    wdt dut (.*);

    localparam logic [31:0] CTRL = 32'h0, LOAD = 32'h4, KICK = 32'h8, COUNT = 32'hc, KEY = 32'h0000_5afe;

    // ── 行为模型：照规格一句一句写 ──
    logic        running = 1'b0;
    logic [31:0] load = 32'd0, count = 32'd0;
    int          hold = 0, bites = 0;
    string       last = "复位";                          // 最近发生的事，报错时告诉读者
    logic        w;
    assign w = psel && penable && pwrite && (pstrb == 4'hf);
    always @(posedge clk) if (!rst) begin
        if (hold > 0) hold = hold - 1;
        if (w && paddr == LOAD && !running) load = pwdata;
        if (w && paddr == CTRL && pwdata[0] && !running && !bite) begin running = 1'b1; count = load; last = "开始"; end
        else if (w && paddr == KICK && pwdata == KEY && running)  begin count = load; last = "喂狗"; end
        else if (running && count == 0) begin running = 1'b0; hold = 16; bites = bites + 1; last = "没有人喂，数到了 0"; end
        else if (running) count = count - 1;
        #1;
        if (bite !== (hold > 0))
            $fatal(1, "FAIL  wdt：%0t，bite 是 %b，应当是 %b。最近发生的事：%s", $realtime, bite, hold > 0, last);
    end

    int          seed = 5, n;
    logic [31:0] got;
    task automatic check(input logic [31:0] a, input logic [31:0] want, input string what);
        m.rd(a, got);
        if (got !== want) $fatal(1, "FAIL  wdt：%0t，%s：读到 %0d，应当是 %0d", $realtime, what, got, want);
    endtask
    initial begin
        $dumpfile("build/wdt.vcd");
        $dumpvars(0, tb_wdt);
        repeat (4) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        m.wr(LOAD, 32'd100); check(LOAD, 32'd100, "LOAD");
        repeat (300) @(negedge clk);                       // 没有开始，就不会动手
        m.wr(CTRL, 32'd1); check(CTRL, 32'd1, "CTRL");
        m.wr(LOAD, 32'd5000); check(LOAD, 32'd100, "走起来以后，LOAD 不许改");
        m.wr(CTRL, 32'd0); check(CTRL, 32'd1, "走起来以后，软件不许关掉它");
        m.wr(KICK, 32'd1);
        repeat (130) @(negedge clk);                       // 喂错了，应当在这段时间里动手
        if (bites != 1) $fatal(1, "FAIL  wdt：测试台自己错了");
        check(CTRL, 32'd0, "动手之后回到没有开始的样子");
        m.gap = 6;
        repeat (400) begin
            m.wr(LOAD, 32'(20 + $unsigned($random(seed)) % 60));
            m.wr(CTRL, 32'd1);
            n = $unsigned($random(seed)) % 12;
            repeat (n) begin
                repeat ($unsigned($random(seed)) % 30) @(negedge clk);
                case ($unsigned($random(seed)) % 6)
                    0:       m.wr(KICK, $random(seed));
                    1:       m.wr(CTRL, 32'd0);
                    2:       m.wr8(KICK, 8'hfe);
                    default: m.wr(KICK, KEY);
                endcase
            end
            while (running || hold > 0) @(negedge clk);
        end
        // 喂狗正好撞在数到 0 的那个周期：前后各扫一遍
        m.gap = 0;
        for (int k = 0; k < 12; k++) begin
            m.wr(LOAD, 32'd10); m.wr(CTRL, 32'd1);
            repeat (k) @(negedge clk);
            m.wr(KICK, KEY);
            while (running || hold > 0) @(negedge clk);
        end
        $display("PASS  wdt：动手 %0d 次，每次都在该动手的那个周期", bites);
        $finish;
    end
endmodule
