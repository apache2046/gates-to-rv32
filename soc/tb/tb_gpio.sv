// gpio 的测试台：输出、输入、两种跳变、写 1 清零
`timescale 1ns/1ps
module tb_gpio;
    logic        clk = 1'b0, rst = 1'b1;
    logic        psel, penable, pwrite, pready, pslverr, irq;
    logic [31:0] paddr, pwdata, prdata, pins_in = 32'd0, pins_out;
    logic [3:0]  pstrb;
    always #5 clk = ~clk;
    apb_master m (.*);
    gpio dut (.*);

    localparam logic [31:0] OUT = 32'h0, IN = 32'h4, IE_RISE = 32'h8, IE_FALL = 32'hc, IP = 32'h10;
    logic [31:0] got;
    task automatic check(input logic [31:0] a, input logic [31:0] want, input string what);
        m.rd(a, got);
        if (got !== want) $fatal(1, "FAIL  gpio：%0d ns，%s：读到 %h，应当是 %h", $time, what, got, want);
    endtask
    task automatic pins(input logic [31:0] v);
        @(negedge clk) pins_in = v;
        repeat (4) @(negedge clk);
    endtask

    int          seed = 5;
    logic [31:0] a, b, up, down, model;
    initial begin
        $dumpfile("build/gpio.vcd");
        $dumpvars(0, tb_gpio);
        repeat (4) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        m.gap = 2;
        m.wr(OUT, 32'hdead_beef); check(OUT, 32'hdead_beef, "OUT 读得回来");
        if (pins_out !== 32'hdead_beef) $fatal(1, "FAIL  gpio：引脚上是 %h", pins_out);
        m.wr8(OUT, 8'h00); check(OUT, 32'hdead_beef, "按字节写不起作用");
        pins(32'h0000_00ff); check(IN, 32'h0000_00ff, "IN"); check(IP, 32'd0, "没有允许，就不记");
        m.wr(IE_RISE, 32'h0000_0f00); m.wr(IE_FALL, 32'h0000_000f);
        pins(32'h0000_0ff0);
        check(IP, 32'h0000_0f0f, "8 – 11 位升、0 – 3 位降");
        if (!irq) $fatal(1, "FAIL  gpio：应当有中断");
        m.wr(IP, 32'h0000_0f01); check(IP, 32'h0000_000e, "写 1 的位清掉，别的留着");
        m.wr(IP, 32'hffff_ffff);
        if (irq) $fatal(1, "FAIL  gpio：全清了，中断线还举着");
        // 清的同一个周期又来了一次跳变：让跳变从早到晚扫过清除的那个时刻，一次都不许丢
        m.gap = 0; m.wr(IE_RISE, 32'h2); m.wr(IE_FALL, 32'h0); pins(32'd0); m.wr(IP, 32'hffff_ffff);
        for (int k = 0; k < 10; k++) begin
            fork
                begin repeat (k) @(negedge clk); pins_in = 32'h2; end
                begin repeat (4) @(negedge clk); m.wr(IP, 32'h1); end
            join
            repeat (4) @(negedge clk);
            check(IP, 32'h2, "清别的位的时候来的跳变");
            pins(32'd0); m.wr(IP, 32'h2);
        end
        m.gap = 2;
        // 随机跳变
        a = pins_in; model = 32'd0;
        repeat (500) begin
            up = $random(seed); down = $random(seed);
            m.wr(IE_RISE, up); m.wr(IE_FALL, down);
            b = $random(seed); pins(b);
            model |= (~a & b & up) | (a & ~b & down);
            a = b;
            check(IP, model, "随机跳变"); check(IN, b, "随机输入");
            up = $random(seed); m.wr(IP, up); model &= ~up;
            if (irq !== (model != 0)) $fatal(1, "FAIL  gpio：中断线是 %b", irq);
        end
        $display("PASS  gpio");
        $finish;
    end
    initial begin
        #2_000_000;
        $fatal(1, "FAIL  gpio：等太久了");
    end
endmodule
