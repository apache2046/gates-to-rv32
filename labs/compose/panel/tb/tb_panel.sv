// 灯控器的测试台。它只碰引脚：从 rx 发命令，从 tx 收回音，数每盏灯亮了多久。里面怎么写，它一概不知道，
// 所以同一份测试台能测每一步改造之后的版本。
//   +n=30  +seed=1          多少轮随机、随机种子
//   +trace=文件             把 tx 和 lamp 的每一次跳变记下来，用来和别的版本逐字节比较
`timescale 1ns/1ps
module tb_panel;
    parameter  int N      = 4;                          // 几路灯
    localparam int CPB    = 8;                          // 一位 8 个周期：仿真快一些
    localparam int TICK   = 50;                         // 一个节拍 50 个周期
    localparam int BIT_NS = 10 * CPB;

    logic         clk = 1'b0, rst = 1'b1, rx = 1'b1, tx;
    logic [N-1:0] lamp;

`ifdef NETLIST                                  // 综合出来的网表：参数已经定死了
    panel dut (.clk, .rst, .rx, .tx, .lamp);
`elsif FIXED_N                                  // 灯数写死的老版本（../step0 – step2），没有 N_LAMP 这个参数
    panel #(.CLK_HZ(1_000_000), .BAUD(1_000_000 / CPB), .TICK_HZ(1_000_000 / TICK))
        dut (.clk, .rst, .rx, .tx, .lamp);
`else
    panel #(.N_LAMP(N), .CLK_HZ(1_000_000), .BAUD(1_000_000 / CPB), .TICK_HZ(1_000_000 / TICK))
        dut (.clk, .rst, .rx, .tx, .lamp);
`endif

    always #5 clk = ~clk;

    localparam logic [1:0] READ = 2'd0, WRITE = 2'd1, WAIT = 2'd2;
    localparam logic [1:0] MODE = 2'd0, LEVEL = 2'd1, RATE = 2'd2;

    // ── 参考模型：每盏灯的三个设定 ──
    logic [1:0]  mode  [16];
    logic [7:0]  level [16];
    logic [7:0]  rate  [16];

    // ── 发命令，记下应当收到的回音 ──
    logic [15:0] want [$], sent [$];
    int          asked = 0, answered = 0, bad = 0, measured = 0;

    task automatic put(input logic [7:0] v, input logic stop);
        rx = 1'b0; #(BIT_NS);
        for (int i = 0; i < 8; i++) begin
            rx = v[i]; #(BIT_NS);
        end
        rx = stop; #(BIT_NS);
        rx = 1'b1;
    endtask

    task automatic ask(input logic [1:0] op, input logic [1:0] field, input logic [3:0] who, input logic [7:0] data);
        logic [7:0] status, value;
        status = 8'h06;
        value  = 8'h00;
        if (op == WAIT) begin
            // 什么也不改
        end else if (op == 2'd3 || field == 2'd3 || int'(who) >= N) begin
            status = 8'h15;                             // 看不懂的命令
        end else if (op == READ) begin
            value = (field == MODE) ? {6'd0, mode[who]} : (field == LEVEL) ? level[who] : rate[who];
        end else begin
            if (field == MODE)  mode[who]  = data[1:0];
            if (field == LEVEL) level[who] = data;
            if (field == RATE)  rate[who]  = data;
        end
        want.push_back({status, value});
        sent.push_back({op, field, who, data});
        asked++;
        put({op, field, who}, 1'b1);
        put(data, 1'b1);
    endtask

    // ── 收回音：和发命令的一方同时进行 ──
    task automatic get(output logic [7:0] v);
        @(negedge tx);
        #(BIT_NS / 2);
        for (int i = 0; i < 8; i++) begin
            #(BIT_NS);
            v[i] = tx;
        end
        #(BIT_NS);
        if (tx !== 1'b1) bad++;
    endtask

    initial forever begin : listener
        logic [7:0]  hi, lo;
        logic [15:0] good, cmd;
        get(hi);
        get(lo);
        if (want.size() == 0) begin
            $display("  多出来一条回音：%h %h", hi, lo);
            bad++;
        end else begin
            good = want.pop_front();
            cmd  = sent.pop_front();
            answered++;
            if ({hi, lo} !== good) begin
                if (bad < 5) $display("  第 %0d 条命令 %h %h：应当回 %h %h，实际回 %h %h", answered, cmd[15:8], cmd[7:0],
                                      good[15:8], good[7:0], hi, lo);
                bad++;
            end
        end
    end

    task automatic settle();                            // 等全部回音到齐
        for (int i = 0; i < 20000 && answered < asked; i++) @(negedge clk);
        if (answered < asked) begin
            $display("FAIL  panel：发了 %0d 条命令，只有 %0d 条有回音", asked, answered);
            $fatal(1);
        end
        repeat (4) @(negedge clk);
    endtask

    // ── 量灯：连看 WIN 个周期，数亮了几个周期，记下头两次跳变的间隔 ──
    localparam int WIN = 3 * 4 * TICK + 50;             // 够 RATE 不大于 3 的灯跳三次
    task automatic measure(input int win);
        int   high [16], first [16], second [16];
        logic last [16];
        for (int i = 0; i < N; i++) begin
            high[i] = 0; first[i] = -1; second[i] = -1; last[i] = lamp[i];
        end
        for (int t = 0; t < win; t++) begin
            @(negedge clk);
            for (int i = 0; i < N; i++) begin
                if (t < 256 && lamp[i]) high[i]++;
                if (lamp[i] !== last[i]) begin
                    if (first[i] < 0)       first[i]  = t;
                    else if (second[i] < 0) second[i] = t;
                    last[i] = lamp[i];
                end
            end
        end
        for (int i = 0; i < N; i++) begin
            int   gap;
            logic ok;
            gap = second[i] - first[i];
            case (mode[i])
                2'd0:    ok = (high[i] == 0);
                2'd1:    ok = (high[i] == 256);
                2'd2:    ok = (high[i] == int'(level[i]));
                default: ok = (first[i] >= 0) && (second[i] >= 0) && (gap == (int'(rate[i]) + 1) * TICK);
            endcase
            measured++;
            if (!ok) begin
                if (bad < 5) $display("  %0d 号灯，MODE=%0d LEVEL=%0d RATE=%0d：256 个周期里亮了 %0d 个，头两次跳变隔 %0d 个周期",
                                      i, mode[i], level[i], rate[i], high[i], gap);
                bad++;
            end
        end
    endtask

    int    rounds = 30, seed = 1, fd = 0, edges = 0;
    string path;

    // 跳变记录：每个下降沿看一眼，tx 或 lamp 和上一次不同，就记下是第几个周期、变成了什么
    logic [N:0] seen = '0;
    int         cycle = 0;
    always @(negedge clk) begin
        cycle++;
        if (fd != 0 && {tx, lamp} !== seen) begin
            $fdisplay(fd, "%0d %b %b", cycle, tx, lamp);
            seen = {tx, lamp};
            edges++;
        end
    end

    initial begin
        int t0;
        void'($value$plusargs("n=%d", rounds));
        void'($value$plusargs("seed=%d", seed));
        void'($urandom(seed));
        if ($value$plusargs("trace=%s", path)) fd = $fopen(path, "w");
        $dumpfile("build/panel.vcd");
        $dumpvars(0, tb_panel);
        for (int i = 0; i < 16; i++) begin
            mode[i] = 2'd0; level[i] = 8'd0; rate[i] = 8'd0;
        end
        repeat (3) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        #(2 * BIT_NS);

        // 1. 固定的几步：最后一盏灯半亮；读回来；第 0 盏闪烁；最后量一遍
        ask(WRITE, LEVEL, 4'(N - 1), 8'h80);
        ask(WRITE, MODE,  4'(N - 1), 8'd2);
        ask(READ,  LEVEL, 4'(N - 1), 8'h00);
        ask(WRITE, RATE,  4'd0,      8'd1);
        ask(WRITE, MODE,  4'd0,      8'd3);
        settle();
        measure(WIN);
        $dumpoff;

        // 2. 看不懂的命令：没有这种操作、没有这个设定、没有这盏灯。别的灯不能受影响
        ask(2'd3,  MODE,  4'd0, 8'd1);
        ask(WRITE, 2'd3,  4'd0, 8'hff);
        if (N < 16) begin
            ask(WRITE, MODE, 4'(N),  8'd1);
            ask(READ,  RATE, 4'd15,  8'd0);
        end
        settle();
        measure(WIN);

        // 3. 传坏了一个字节：连同它的另一半一起丢掉，不影响后面的命令
        put({WRITE, MODE, 4'd0}, 1'b1);
        put(8'd1, 1'b0);
        #(4 * BIT_NS);
        ask(READ, MODE, 4'd0, 8'd0);
        settle();

        // 4. WAIT 要等够时间；等的时候后面的命令在队列里排着，最多 8 条
        ask(WAIT, MODE, 4'd0, 8'd30);
        t0 = $time;
        for (int i = 0; i < 8; i++) ask(WRITE, LEVEL, 4'(i % N), 8'(17 * i + 3));
        if (answered != asked - 9) begin
            $display("  WAIT 30 还没到时间，就有了回音");
            bad++;
        end
        settle();
        if ($time - t0 < 29 * TICK * 10) begin
            $display("  WAIT 30 只等了 %0d 个周期", ($time - t0) / 10);
            bad++;
        end

        // 5. 随机：每一轮连发几条命令，再量一遍所有的灯
        for (int r = 0; r < rounds && bad == 0; r++) begin
            for (int k = $urandom_range(1, 6); k > 0; k--) begin
                logic [1:0] op, field;
                op    = ($urandom_range(0, 9) < 7) ? WRITE : 2'($urandom_range(0, 3));
                field = 2'($urandom_range(0, 9) == 0 ? 3 : $urandom_range(0, 2));
                // 灯号多半合法，偶尔越界；RATE 取得小，免得等太久
                ask(op, field, ($urandom_range(0, 7) == 0) ? 4'($urandom_range(0, 15)) : 4'($urandom_range(0, N - 1)),
                    (op == WAIT || field == RATE) ? 8'($urandom_range(0, 3)) : 8'($urandom_range(0, 255)));
            end
            settle();
            measure(WIN);
        end

        // 6. 一次很慢的闪烁：RATE 的高位也要管用
        if (bad == 0) begin
            ask(WRITE, MODE, 4'd0, 8'd0);
            ask(WRITE, RATE, 4'd0, 8'd130);
            ask(WRITE, MODE, 4'd0, 8'd3);
            settle();
            measure(3 * 131 * TICK);
        end

        if (fd != 0) $fclose(fd);
        if (bad != 0) begin
            $display("FAIL  panel：%0d 处不对（%0d 条命令，量了 %0d 次灯）", bad, asked, measured);
            $fatal(1);
        end
        $display("PASS  panel：%0d 路灯，%0d 条命令的回音全对，%0d 次量到的亮灭全对", N, asked, measured);
        if (fd != 0) $display("      %0d 次跳变记进了 %s", edges, path);
        $finish;
    end
endmodule
