// 随机的包，长 1 – 16，三成是坏的。参考模型：好包收完的那一刻才进队列，出口上只许出现队列里有的
`timescale 1ns/1ps
module tb_pktfifo;
    localparam int DEPTH = 16;
    logic       clk = 1'b0;
    logic       rst, in_valid, in_ready, in_last, in_bad, out_valid, out_ready, out_last;
    logic [7:0] in_data, out_data;
    logic [8:0] q [$];                       // 读出端应当看得见的数
    logic [8:0] pkt [$];                     // 正在收的这一包
    logic [8:0] want;
    logic       took;
    int         sp, kp, left, good, dropped, words, rule, longest;

    pktfifo #(.WIDTH(8), .DEPTH(DEPTH)) dut (.*);
    hs_watch #(.NAME("出口"), .WIDTH(9)) eye (.clk, .rst, .valid(out_valid), .ready(out_ready), .data({out_last, out_data}), .errors(rule));

    always #5 clk = ~clk;
    always @(negedge clk) out_ready <= !rst && (int'($urandom % 100) < kp);

    // 上游：没被收下就举着不变
    always @(posedge clk) took <= !rst && in_valid && in_ready;
    always @(negedge clk) begin
        if (rst) begin
            in_valid <= 1'b0; in_data <= 'x; in_last <= 1'bx; in_bad <= 1'bx;
            left = 1 + int'($urandom % longest);
        end else begin
            if (took) left = (left == 1) ? 1 + int'($urandom % longest) : left - 1;
            if (took || !in_valid) begin
                if (int'($urandom % 100) < sp) begin
                    in_valid <= 1'b1; in_data <= 8'($urandom); in_last <= (left == 1);
                    in_bad   <= (left == 1) ? ($urandom % 10 < 3) : 1'bx;
                end else begin
                    in_valid <= 1'b0; in_data <= 'x; in_last <= 1'bx; in_bad <= 1'bx;
                end
            end
        end
    end

    always @(posedge clk) begin
        if (rst) begin
            q.delete(); pkt.delete();
        end else begin
            // 先看出口：这个周期看得见的，只能是以前就收完的包
            if (out_valid === 1'b1 && q.size() == 0) $fatal(1, "%0t ps：没有收完整的好包，出口上却有数 %h", $time, out_data);
            if (out_valid !== 1'b1 && q.size() != 0) $fatal(1, "%0t ps：里面有 %0d 个数可以给，out_valid 却不是 1", $time, q.size());
            if (out_valid && out_ready) begin
                want = q.pop_front();
                words++;
                if ({out_last, out_data} !== want) $fatal(1, "%0t ps：应当是 %h（last = %b），收到 %h（last = %b）", $time, want[7:0], want[8], out_data, out_last);
            end
            // 再看入口
            if (in_ready !== (q.size() + pkt.size() + int'(out_valid && out_ready) < DEPTH))
                $fatal(1, "%0t ps：in_ready 是 %b，里面占着 %0d 格", $time, in_ready, q.size() + pkt.size() + int'(out_valid && out_ready));
            if (in_valid && in_ready) begin
                pkt.push_back({in_last, in_data});
                if (in_last) begin
                    if (in_bad) dropped++;
                    else begin
                        good++;
                        foreach (pkt[i]) q.push_back(pkt[i]);
                    end
                    pkt.delete();
                end
            end
        end
    end

    task automatic run(input int s, input int k, input int len, input int cycles);
        @(negedge clk) rst = 1'b1;
        sp = s; kp = k; longest = len;
        repeat (2) @(negedge clk);
        rst = 1'b0;
        repeat (cycles) @(negedge clk);
        if (rule != 0) $fatal(1, "pktfifo：出口上违反了握手的规矩");
    endtask

    initial begin
        $dumpfile("build/pktfifo.vcd");
        $dumpvars(0, tb_pktfifo);
        rst = 1'b1; sp = 0; kp = 0; longest = 1;
        good = 0; dropped = 0; words = 0;
        run(100, 100,  4, 3000);
        run( 80,  40,  8, 3000);
        run( 60,  80, 16, 6000);
        run(100,  20,  3, 3000);
        if (good < 500 || dropped < 200) $fatal(1, "只有 %0d 个好包、%0d 个坏包，这个测试没有测到东西", good, dropped);
        $display("PASS  pktfifo：%0d 个好包原样出来，%0d 个坏包一点痕迹也没有", good, dropped);
        $finish;
    end
endmodule
