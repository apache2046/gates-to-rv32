// clint 的测试台：计时、比较、软件中断，还有“64 位的数分两次写”时不许冒出来的假中断
`timescale 1ns/1ps
module tb_clint;
    logic        clk = 1'b0, rst = 1'b1;
    logic        psel, penable, pwrite, pready, pslverr, irq_software, irq_timer;
    logic [31:0] paddr, pwdata, prdata;
    logic [3:0]  pstrb;
    logic [63:0] mtime;
    always #5 clk = ~clk;
    apb_master m (.*);
    clint #(.TICK(5)) dut (.*);

    localparam logic [31:0] MSIP = 32'h0, CMP_LO = 32'h4000, CMP_HI = 32'h4004, TIME_LO = 32'hbff8, TIME_HI = 32'hbffc;
    logic [31:0] lo, hi, a, b;
    int          t0, fired = 0;
    always @(posedge clk) if (!rst && irq_timer) fired++;

    initial begin
        $dumpfile("build/clint.vcd");
        $dumpvars(0, tb_clint);
        repeat (4) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        m.gap = 4;
        m.rd(CMP_HI, hi); m.rd(CMP_LO, lo);
        if ({hi, lo} !== '1) $fatal(1, "FAIL  clint：复位后的 mtimecmp 是 %h，应当全 1", {hi, lo});

        // 每 5 个周期加 1
        m.rd(TIME_LO, a); t0 = int'($time);
        repeat (1000) @(negedge clk);
        m.rd(TIME_LO, b);
        if (int'(b - a) < (int'($time) - t0) / 50 - 1 || int'(b - a) > (int'($time) - t0) / 50 + 1)
            $fatal(1, "FAIL  clint：%0d 个周期里 mtime 加了 %0d", (int'($time) - t0) / 10, b - a);

        // 低 32 位进位到高 32 位
        m.wr(TIME_LO, 32'hffff_fff8); m.wr(TIME_HI, 32'd2);
        repeat (100) @(negedge clk);
        m.rd(TIME_HI, hi);
        if (hi !== 32'd3) $fatal(1, "FAIL  clint：低位走完一圈，高位应当进到 3，读到 %0d", hi);

        // 约一个将来的时刻。先把高位写成全 1，再写低位，最后写高位：中途不会比 mtime 小
        fired = 0;
        m.wr(CMP_HI, 32'hffff_ffff); m.wr(CMP_LO, 32'h0000_0100); m.wr(CMP_HI, 32'd3);
        if (fired != 0 || irq_timer) $fatal(1, "FAIL  clint：时间还没到就中断了");
        t0 = 0;
        while (!irq_timer) begin @(negedge clk) t0++; if (t0 > 3000) $fatal(1, "FAIL  clint：到点了没有中断"); end
        if (mtime !== 64'h3_0000_0100) $fatal(1, "FAIL  clint：中断来的时候 mtime 是 %h", mtime);
        // 改约到更晚：中断线要放下
        m.wr(CMP_LO, 32'h0000_1000);
        @(negedge clk);
        if (irq_timer) $fatal(1, "FAIL  clint：mtimecmp 改大以后，中断线还举着");
        // 高位更大、低位更小：只比低 32 位的写法会在这里露馅
        m.wr(CMP_HI, 32'd4); m.wr(CMP_LO, 32'd0);
        repeat (3) @(negedge clk);
        if (irq_timer) $fatal(1, "FAIL  clint：mtime = %h，mtimecmp = 4_00000000，还没到", mtime);

        // 软件中断；窄的写不起作用
        m.wr(MSIP, 32'hffff_ffff); m.rd(MSIP, a);
        if (a !== 32'd1 || !irq_software) $fatal(1, "FAIL  clint：msip 只有第 0 位，读到 %h", a);
        m.wr8(MSIP, 8'h00);
        if (!irq_software) $fatal(1, "FAIL  clint：按字节写不应当起作用");
        m.wr(MSIP, 32'd0);
        if (irq_software) $fatal(1, "FAIL  clint：msip 清不掉");
        m.rd(32'h0000_8000, a);
        if (a !== 32'd0 || m.failed) $fatal(1, "FAIL  clint：没有寄存器的地方应当读出 0");
        $display("PASS  clint");
        $finish;
    end
    initial begin
        #2_000_000;
        $fatal(1, "FAIL  clint：等太久了");
    end
endmodule
