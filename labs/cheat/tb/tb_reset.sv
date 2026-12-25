// 复位、同步器和跨时钟域的例子：两个互不相干的时钟，信号在任意时刻到来
`timescale 1ns/1ps
module tb_reset;
    logic clk = 1'b0, clk_b = 1'b0;
    always #5   clk   = ~clk;                   // 10 ns
    always #3.7 clk_b = ~clk_b;                 // 7.4 ns：和 clk 没有整数关系

    int errors = 0, checks = 0;
    task automatic check(input string what, input logic [63:0] got, input logic [63:0] want);
        checks++;
        if (got !== want) begin
            errors++;
            if (errors <= 10) $display("FAIL  %0t  %s：得到 %h，应当是 %h", $realtime, what, got, want);
        end
    endtask

    logic arst = 1'b0, rst_n = 1'b1, rst_a = 1'b1, pulse_a = 1'b0;
    logic s_rst, d_async = 1'b0, q_sync, pulse_b;
    logic [7:0] d = 8'h5A, q_arst;
    dff_arst   u_ar (.clk, .rst_n, .d, .q(q_arst));
    rst_sync   u_rs (.clk, .arst, .rst(s_rst));
    sync2      u_s2 (.clk, .d(d_async), .q(q_sync));
    pulse_sync u_ps (.clk_a(clk), .rst_a, .pulse_a, .clk_b, .rst_b(rst_a), .pulse_b);

    // 反方向：快时钟的窄脉冲送到慢时钟。不先变成电平的话，窄脉冲可能整个落在两个慢沿之间
    logic pulse_f = 1'b0, pulse_s;
    int   sent_f = 0, got_s = 0;
    pulse_sync u_pf (.clk_a(clk_b), .rst_a, .pulse_a(pulse_f),
                     .clk_b(clk), .rst_b(rst_a), .pulse_b(pulse_s));
    always @(posedge clk) got_s += int'(pulse_s);

    // pulse_b 每个脉冲恰好宽一个 clk_b 周期，个数和发出去的一样
    int sent = 0, got = 0, wide = 0;
    logic pb_q = 1'b0;
    always @(posedge clk_b) begin
        got += int'(pulse_b);
        if (pulse_b && pb_q) wide++;
        pb_q <= pulse_b;
    end

    // 复位撤销只发生在 clk 的上升沿附近
    realtime t_edge = 0, t_fall = 0;
    always @(posedge clk) t_edge = $realtime;
    always @(negedge s_rst) begin
        t_fall = $realtime;
        check("rst_sync 撤销对齐到 clk 的沿", t_fall - t_edge < 0.01, 1);
    end

    initial begin
        // 异步复位：在一拍的中间拉低，立刻清零
        repeat (3) @(posedge clk);
        #2 rst_n = 1'b0;
        #0.5 check("dff_arst 立刻清零", q_arst, 0);
        #1 rst_n = 1'b1;
        @(posedge clk); #1 check("dff_arst 恢复工作", q_arst, 8'h5A);

        // 复位同步器：拉高立刻起作用，撤销要等两个沿
        for (int k = 0; k < 40; k++) begin
            #(1.0 + 0.37 * k) arst = 1'b1;
            #0.1 check("rst_sync 立刻复位", s_rst, 1);
            #(12.3 + 0.31 * k) arst = 1'b0;
            #0.1 check("rst_sync 不会马上撤销", s_rst, 1);
            repeat (2) @(posedge clk);
            #0.1 check("rst_sync 第二个沿撤销", s_rst, 0);
            @(negedge clk);
        end

        // 两级同步器：任意时刻变，两个沿之内跟上
        rst_a = 1'b0;
        for (int k = 0; k < 200; k++) begin
            #($urandom_range(90) / 10.0) d_async = ~d_async;
            repeat (3) @(posedge clk);
            #0.1 check("sync2 跟上了", q_sync, d_async);
        end

        // 脉冲同步器：200 个脉冲，间隔 4 拍以上，一个不多一个不少
        for (int k = 0; k < 200; k++) begin
            @(negedge clk) pulse_a = 1'b1;
            @(negedge clk) pulse_a = 1'b0;
            sent++;
            repeat (3 + $urandom_range(6)) @(negedge clk);
        end
        repeat (6) @(posedge clk_b);
        #0.1 check("pulse_sync 收到的脉冲数", got, sent);
        check("pulse_sync 没有拉宽的脉冲", wide, 0);
        for (int k = 0; k < 200; k++) begin
            @(negedge clk_b) pulse_f = 1'b1;
            @(negedge clk_b) pulse_f = 1'b0;
            sent_f++;
            repeat (5 + $urandom_range(6)) @(negedge clk_b);
        end
        repeat (6) @(posedge clk);
        #0.1 check("pulse_sync 从快到慢收到的脉冲数", got_s, sent_f);

        if (errors != 0) begin $display("FAIL  tb_reset：%0d 处不符", errors); $fatal(1); end
        $display("PASS  tb_reset：复位和跨时钟域的 4 个例子，核对 %0d 次，两个方向共 %0d 个脉冲全部收到", checks, sent + sent_f);
        $finish;
    end
endmodule
