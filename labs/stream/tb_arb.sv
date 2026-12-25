// 四家抢一个出口：固定优先级和轮流各一份，接快慢相同的四个上游。
// 数据的高两位是谁送的，低六位是它自己的编号，所以在出口上能分别核对四家的次序。
`timescale 1ns/1ps
module tb_arb;
    logic            clk = 1'b0;
    logic            rst;
    int              pct [4];
    int              kpct;
    logic [3:0]      fv, fr, rv, rr;
    logic [3:0][7:0] fd, rd;
    logic            f_valid, f_ready, r_valid, r_ready;
    logic [7:0]      f_data, r_data;
    int              f_rule, r_rule, errors;
    int              n     [2][4];          // [0] 固定优先级，[1] 轮流：每一家已经走了几个
    int              stood [2][4];          // 每一家举着 valid，已经连着看别人走了几个
    int              most  [2];

    arb_fixed #(.N(4), .WIDTH(8)) dut_f (.clk, .rst, .in_valid(fv), .in_ready(fr), .in_data(fd), .out_valid(f_valid), .out_ready(f_ready), .out_data(f_data));
    arb_rr    #(.N(4), .WIDTH(8)) dut_r (.clk, .rst, .in_valid(rv), .in_ready(rr), .in_data(rd), .out_valid(r_valid), .out_ready(r_ready), .out_data(r_data));
    hs_watch #(.NAME("固定优先级的出口"), .LIMIT(100000)) wf (.clk, .rst, .valid(f_valid), .ready(f_ready), .data(f_data), .errors(f_rule));
    hs_watch #(.NAME("轮流的出口"), .LIMIT(100000))       wr (.clk, .rst, .valid(r_valid), .ready(r_ready), .data(r_data), .errors(r_rule));

    // 每一家送 6 位的编号，前面贴上 2 位的“我是谁”
    for (genvar i = 0; i < 4; i++) begin : g
        int         s0, s1;
        logic [5:0] d0, d1;
        assign fd[i] = {2'(i), d0};
        assign rd[i] = {2'(i), d1};
        rand_src #(.WIDTH(6)) a (.clk, .rst, .pct(pct[i]), .limit(1000000), .valid(fv[i]), .ready(fr[i]), .data(d0), .sent(s0));
        rand_src #(.WIDTH(6)) b (.clk, .rst, .pct(pct[i]), .limit(1000000), .valid(rv[i]), .ready(rr[i]), .data(d1), .sent(s1));
    end

    always #5 clk = ~clk;
    always @(negedge clk) begin
        f_ready <= !rst && (int'($urandom % 100) < kpct);
        r_ready <= !rst && (int'($urandom % 100) < kpct);
    end

    // 出口上走了一个：核对它是不是那一家的下一个，再给其他正在等的各记一次
    task automatic take(input int u, input logic [3:0] valid, input logic [7:0] data);
        int i;
        i = int'(data[7:6]);
        if (data[5:0] !== 6'(n[u][i])) begin
            errors++;
            if (errors <= 3) $display("FAIL  %0t ps：第 %0d 家的编号应当是 %h，收到 %h", $time, i, 6'(n[u][i]), data[5:0]);
        end
        n[u][i]++;
        for (int j = 0; j < 4; j++) begin
            if (j == i || !valid[j]) stood[u][j] = 0;
            else                     stood[u][j]++;
            if (stood[u][j] > most[u]) most[u] = stood[u][j];
        end
    endtask

    always @(posedge clk) begin
        if (!rst) begin
            if (f_valid && f_ready) take(0, fv, f_data);
            if (r_valid && r_ready) take(1, rv, r_data);
        end
    end

    task automatic run(input int p, input int kp, input int cycles);
        @(negedge clk) rst = 1'b1;
        kpct = kp;
        for (int i = 0; i < 4; i++) begin
            pct[i] = p;
            n[0][i] = 0; n[1][i] = 0; stood[0][i] = 0; stood[1][i] = 0;
        end
        most[0] = 0; most[1] = 0;
        repeat (2) @(negedge clk);
        rst = 1'b0;
        for (int i = 0; i < cycles && errors + f_rule + r_rule == 0; i++) @(negedge clk);
        if (errors != 0)          $fatal(1, "arb：收到的数不对");
        if (f_rule + r_rule != 0) $fatal(1, "arb：出口上违反了握手的规矩");
    endtask

    initial begin
        $dumpfile("build/arb.vcd");
        $dumpvars(0, tb_arb);
        errors = 0;
        run(100, 100, 401);
        $display("四家一直有数，出口一直收，400 个里各占几个：");
        $display("  固定优先级 %4d %4d %4d %4d", n[0][0], n[0][1], n[0][2], n[0][3]);
        $display("  轮流       %4d %4d %4d %4d", n[1][0], n[1][1], n[1][2], n[1][3]);
        for (int i = 1; i < 4; i++)                       // 一直都有数的时候，谁也不会比谁多走两个
            if (n[1][i] > n[1][0] || n[1][i] < n[1][0] - 1) $fatal(1, "arb：轮流得不公平");
        run(30, 70, 20000);
        $display("四家时有时无，出口时收时停，举着 valid 最多看别人走几个：");
        $display("  固定优先级 %4d", most[0]);
        $display("  轮流       %4d", most[1]);
        if (most[1] > 3) $fatal(1, "arb：轮流的仲裁器让一家看着别人走了 %0d 个", most[1]);
        $display("PASS  arb：四家各自的次序都没有乱");
        $finish;
    end
    initial #100000 $dumpoff;                  // 后面都是随机测试，波形不记了
endmodule
