// 四路各自送长短不一的包，中途还会歇。数据的高两位是哪一路，低六位是那一路的编号
`timescale 1ns/1ps
module tb_pktmerge;
    logic            clk = 1'b0;
    logic            rst;
    int              sp, kp;
    logic [3:0]      in_valid, in_ready, in_last;
    logic [3:0][7:0] in_data;
    logic            out_valid, out_ready, out_last;
    logic [7:0]      out_data;
    int              rule, errors, words, packets;
    int              n     [4];                   // 每一路已经过去几个数
    int              stood [4];                   // 每一路举着包头，已经看着别人走了几包
    logic            open;                        // 有一包走到一半
    int              who, most, src;

    pktmerge #(.N(4), .WIDTH(8)) dut (.*);
    hs_watch #(.NAME("出口"), .WIDTH(9)) eye (.clk, .rst, .valid(out_valid), .ready(out_ready), .data({out_last, out_data}), .errors(rule));

    always #5 clk = ~clk;
    always @(negedge clk) out_ready <= !rst && (int'($urandom % 100) < kp);

    // 一路上游：包长 1 – 6，送出的数带着自己的编号
    for (genvar i = 0; i < 4; i++) begin : g
        logic       took;
        logic [5:0] seq;
        int         left;
        always @(posedge clk) took <= !rst && in_valid[i] && in_ready[i];
        always @(negedge clk) begin
            if (rst) begin
                in_valid[i] <= 1'b0; seq = '0; left = 1 + int'($urandom % 6);
                in_data[i] <= 'x; in_last[i] <= 1'bx;
            end else begin
                if (took) begin
                    seq++;
                    left = (left == 1) ? 1 + int'($urandom % 6) : left - 1;
                end
                if (took || !in_valid[i]) begin
                    if (int'($urandom % 100) < sp) begin
                        in_valid[i] <= 1'b1; in_data[i] <= {2'(i), seq}; in_last[i] <= (left == 1);
                    end else begin
                        in_valid[i] <= 1'b0; in_data[i] <= 'x; in_last[i] <= 1'bx;
                    end
                end
            end
        end
    end

    task automatic say(input string what);
        errors++;
        if (errors <= 3) $display("FAIL  %0t ps：%s", $time, what);
    endtask

    always @(posedge clk) begin
        if (rst) begin
            open = 1'b0; words = 0; packets = 0; most = 0; errors = 0;
            for (int i = 0; i < 4; i++) begin n[i] = 0; stood[i] = 0; end
        end else if (out_valid && out_ready) begin
            src = int'(out_data[7:6]);
            if (open && src != who) say($sformatf("第 %0d 路的包还没有完，第 %0d 路插了进来", who, src));
            if (out_data[5:0] !== 6'(n[src])) say($sformatf("第 %0d 路应当送编号 %h，收到 %h", src, 6'(n[src]), out_data[5:0]));
            n[src]++;
            words++;
            who  = src;
            open = !out_last;
            if (out_last === 1'b1) begin
                packets++;
                for (int j = 0; j < 4; j++) begin
                    if (j == src || !in_valid[j]) stood[j] = 0;
                    else                          stood[j]++;
                    if (stood[j] > most) most = stood[j];
                end
            end
        end
    end

    task automatic run(input int s, input int k, input int cycles);
        @(negedge clk) rst = 1'b1;
        sp = s; kp = k;
        repeat (2) @(negedge clk);
        rst = 1'b0;
        for (int i = 0; i < cycles && errors == 0 && rule == 0; i++) @(negedge clk);
        if (errors != 0) $fatal(1, "pktmerge：包搅在一起了");
        if (rule != 0)   $fatal(1, "pktmerge：出口上违反了握手的规矩");
        if (most > 3)    $fatal(1, "pktmerge：有一路看着别人走了 %0d 包", most);
        if (k != 0 && words < cycles / 8) $fatal(1, "pktmerge：%0d 个周期只过了 %0d 个数", cycles, words);
    endtask

    initial begin
        $dumpfile("build/pktmerge.vcd");
        $dumpvars(0, tb_pktmerge);
        rst = 1'b1; sp = 0; kp = 0;
        run(100, 100, 400);
        if (words < 395) $fatal(1, "pktmerge：四路一直有数、出口一直收，400 个周期却只过了 %0d 个", words);
        repeat (20) run(10, 0, 40);               // 出口堵着，四路先后到：已经摆在出口上的包头也不许换
        run(50, 60, 6000);
        run(20, 90, 6000);
        $display("PASS  pktmerge：%0d 包，没有一包被打断，最多等别人 %0d 包", packets, most);
        $finish;
    end
endmodule
