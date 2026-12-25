// 不背答案：三道题都现场模拟一遍，看最高积到几个，再和填的数比
`timescale 1ns/1ps
module tb_depth;
    logic [15:0] a, b, c;
    int          wrong = 0;

    depth dut (.*);

    // 突发 burst 个，下游每 p 个周期收 r 个；下游的节奏从哪里开始都试一遍，返回最坏的水位
    function automatic int level(input int burst, input int r, input int p);
        int most, stock, sent, cyc, take;
        most = 0;
        for (int phase = 0; phase < p; phase++) begin
            stock = 0; sent = 0; cyc = 0;
            while (sent < burst) begin
                take = (stock > 0 && ((cyc + phase) % p) < r) ? 1 : 0;     // 看的是这个周期开始时有没有
                stock = stock + 1 - take;
                sent++;
                cyc++;
                if (stock > most) most = stock;
            end
        end
        level = most;
    endfunction

    // 每 100 个周期来 n 个，成一段；两个相邻的 100 周期里，这两段的起点各试一遍
    function automatic int window(input int n, input int r, input int p);
        int most, stock, take, come;
        most = 0;
        for (int s0 = 0; s0 <= 100 - n; s0 += 4) for (int s1 = 0; s1 <= 100 - n; s1 += 4) for (int phase = 0; phase < p; phase++) begin
            stock = 0;
            for (int t = 0; t < 200; t++) begin
                come = ((t < 100 && t >= s0 && t < s0 + n) || (t >= 100 && t - 100 >= s1 && t - 100 < s1 + n)) ? 1 : 0;
                take = (stock > 0 && ((t + phase) % p) < r) ? 1 : 0;
                stock = stock + come - take;
                if (stock > most) most = stock;
            end
        end
        window = most;
    endfunction

    // 第 0 个周期喊停；上游第 back 个周期起停手；发出来的数要走 there 个周期
    function automatic int trip(input int back, input int there);
        int n;
        n = 0;
        for (int t = -there; t < back; t++) if (t + there >= 0) n++;        // 第 t 个周期发的，第 t + there 个周期到
        trip = n;
    endfunction

    task automatic check(input string name, input logic [15:0] got, input int want);
        if (got === 16'(want)) $display("  %s   %0d，对", name, got);
        else begin
            wrong++;
            if (got === 16'd0)              $display("  %s   还没有填", name);
            else if (int'(got) < want)      $display("  %s   %0d 不够，会溢出", name, got);
            else                            $display("  %s   %0d 够用，但不是最小的", name, got);
        end
    endtask

    initial begin
        #1;
        check("a", a, level(48, 1, 3));
        check("b", b, window(60, 3, 5));
        check("c", c, trip(4, 2));
        if (wrong != 0) $fatal(1, "depth：还有 %0d 道不对", wrong);
        $display("PASS  depth：三个深度都算对了");
        $finish;
    end
endmodule
