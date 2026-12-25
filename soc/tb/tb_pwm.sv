// pwm 的测试台。旁边放一份按规格写的模型，每个时钟周期比一次引脚；软件在随机的时刻改 PERIOD、PRESCALE 和 DUTY。
//   另外盯着引脚：一圈之内只许先高后低变一次，中途改设置也不许多出一个脉冲
`timescale 1ns/1ps
module tb_pwm;
    logic        clk = 1'b0, rst = 1'b1;
    logic        psel, penable, pwrite, pready, pslverr, irq;
    logic [31:0] paddr, pwdata, prdata;
    logic [3:0]  pstrb, pwm_out;
    always #5 clk = ~clk;
    apb_master m (.*);
    pwm dut (.*);

    // 只给波形看：第 0 路的引脚，软件写的占空比，正在用的占空比
    logic        pin0;
    logic [31:0] written, in_use;
    assign pin0    = pwm_out[0];
    assign written = dut.want_duty[0];
    assign in_use  = dut.duty[0];

    localparam logic [31:0] CTRL = 32'h00, PRESCALE = 32'h04, PERIOD = 32'h08, COUNT = 32'h0c, IP = 32'h10, DUTY = 32'h20;
    logic [31:0] got;
    task automatic check(input logic [31:0] a, input logic [31:0] want, input string what);
        m.rd(a, got);
        if (got !== want) $fatal(1, "FAIL  pwm：%0d ns，%s：读到 %0d，应当是 %0d", $time, what, got, want);
    endtask

    // ── 模型：记住软件写了什么；每走完一圈（或者停着的时候）换上 ──
    int         s_pre = 0, s_per = -1, s_duty [0:3], pre = 0, per = -1, duty [0:3], div = 0, cnt = 0, laps = 0;
    logic       en = 1'b0, wrap;
    logic [3:0] want = 4'd0;
    initial for (int i = 0; i < 4; i++) begin s_duty[i] = 0; duty[i] = 0; end
    always @(posedge clk) if (!rst) begin
        for (int i = 0; i < 4; i++) want[i] = en && ($unsigned(cnt) < $unsigned(duty[i]));
        wrap = en && div == pre && cnt == per;
        if (!en || wrap) begin
            div = 0; cnt = 0; pre = s_pre; per = s_per;
            for (int i = 0; i < 4; i++) duty[i] = s_duty[i];
        end else if (div == pre) begin div = 0; cnt++; end
        else div++;
        if (wrap) laps++;
        if (psel && penable && pwrite) case (paddr[7:0])
            8'h00: en = pwdata[0];
            8'h04: s_pre = pwdata;
            8'h08: s_per = pwdata;
            8'h20, 8'h24, 8'h28, 8'h2c: s_duty[paddr[3:2]] = pwdata;
            default: ;
        endcase
    end
    always @(negedge clk) if (!rst && pwm_out !== want)
        $fatal(1, "FAIL  pwm：%0d ns，引脚是 %b，应当是 %b（COUNT = %0d）", $time, pwm_out, want, cnt);

    // ── 一圈里最多升起来一次 ──
    int rises [0:3], seen = 0;
    logic [3:0] was = 4'd0;
    always @(negedge clk) begin
        if (laps != seen || !en) begin seen = laps; for (int i = 0; i < 4; i++) rises[i] = 0; end
        for (int i = 0; i < 4; i++) if (pwm_out[i] === 1'b1 && was[i] === 1'b0) begin
            rises[i]++;
            if (rises[i] > 1) $fatal(1, "FAIL  pwm：%0d ns，第 %0d 路在一圈里升起来两次", $time, i);
        end
        was = pwm_out;
    end

    int seed = 5, laps0;
    initial begin
        $dumpfile("build/pwm.vcd");
        $dumpvars(0, tb_pwm);
        repeat (4) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        check(PERIOD, 32'hffff_ffff, "复位值");
        // ── 波形用：一圈 10 格，占空比 3 → 中途改成 7 ──
        m.wr(PERIOD, 32'd9); m.wr(DUTY, 32'd3); m.wr(DUTY + 4, 32'd10); m.wr(CTRL, 32'd3);
        repeat (14) @(negedge clk);
        m.wr(DUTY, 32'd7);
        repeat (24) @(negedge clk);
        if (irq !== 1'b1) $fatal(1, "FAIL  pwm：走完了好几圈，应当有中断");
        m.wr(IP, 32'd1);
        repeat (20) @(negedge clk);
        if (irq !== 1'b1) $fatal(1, "FAIL  pwm：清过以后又走完一圈，应当再来一次");
        m.wr(CTRL, 32'd1);
        @(negedge clk) if (irq !== 1'b0) $fatal(1, "FAIL  pwm：IE = 0，不该有中断");
        check(IP, 32'd1, "IE = 0 时照样记着");
        m.wr(CTRL, 32'd0); m.wr(IP, 32'd1); check(IP, 32'd0, "清掉了");
        // ── 随机 ──
        m.gap = 9;
        repeat (400) begin
            case ($unsigned($random(seed)) % 8)
                0: m.wr(PERIOD, 32'($unsigned($random(seed)) % 24));
                1: m.wr(PRESCALE, 32'($unsigned($random(seed)) % 4));
                2: begin
                    laps0 = laps; m.wr(IP, 32'd1); m.rd(IP, got);
                    if (laps == laps0 && got[0] !== 1'b0) $fatal(1, "FAIL  pwm：没有走完一圈，IP 却是 1");
                end
                3: if ($unsigned($random(seed)) % 4 == 0) m.wr(CTRL, 32'($random(seed) & 3)); else m.wr(CTRL, 32'd1);
                default: begin m.wr(DUTY + 32'(4 * ($unsigned($random(seed)) % 4)), 32'($unsigned($random(seed)) % 26)); end
            endcase
        end
        m.wr(DUTY, 32'd5); check(DUTY, 32'd5, "DUTY0 读得回来");
        $display("PASS  pwm：走了 %0d 圈，每个周期都和模型一致", laps);
        $finish;
    end
    initial begin
        #5_000_000;
        $fatal(1, "FAIL  pwm：等太久了");
    end
endmodule
