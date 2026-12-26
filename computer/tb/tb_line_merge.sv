// line_merge 的测试台：一边从电脑传文件，一个字节挨着一个字节，一边有人在敲键盘。哪一边都不许丢、不许乱、不许拼错。
//   电脑来的字节最高位是 0，低 7 位一直往上数；键盘来的最高位是 1，也一直往上数。收到的每个字节一看就知道是谁的、是不是该来的那一个。
//   电脑那一头是标准的 38 400，这一头转发用的是芯片自己分频出来的 39 062。
//   +pc=波特率  换一个电脑的速度，默认 38400      +n=个数
`timescale 1ns/1ps
module tb_line_merge;
    logic       clk = 1'b0, rst = 1'b1, tick;
    logic       line_in = 1'b1, line_out, valid = 1'b0, ready;
    logic [7:0] data = 8'h80;
    always #20 clk = !clk;
    logic [5:0] cnt = 6'd0;
    assign tick = (cnt == 6'd0);
    always_ff @(posedge clk) cnt <= tick ? 6'd39 : cnt - 6'd1;         // 25 MHz ÷ 40 ÷ 16 = 39 062

    line_merge dut (.clk, .rst, .tick, .line_in, .line_out, .valid, .data, .ready);

    // ── 处理器那一头：一个普通的串口接收器 ──
    logic       got, frame_err, brk;
    logic [7:0] ch;
    uart16_rx u_rx (.clk, .rst, .tick, .rx(line_out), .got, .data(ch), .frame_err, .brk);

    int         n_pc = 0, n_key = 0, sent_pc = 0, sent_key = 0, total, baud, worst = 0;
    realtime    bit_time;
    logic [6:0] want_pc = 7'd0, want_key = 7'd0;
    always @(posedge clk) if (!rst && got) begin
        if (frame_err) $fatal(1, "FAIL  line_merge：%0t，停止位不对，收到 %b", $realtime, ch);
        if (ch[7]) begin
            if (ch[6:0] !== want_key) $fatal(1, "FAIL  line_merge：%0t，键盘的字节收到 %0d，应该是 %0d", $realtime, ch[6:0], want_key);
            want_key <= want_key + 7'd1;
            n_key++;
        end else begin
            if (ch[6:0] !== want_pc) $fatal(1, "FAIL  line_merge：%0t，电脑的字节收到 %0d，应该是 %0d", $realtime, ch[6:0], want_pc);
            want_pc <= want_pc + 7'd1;
            n_pc++;
            if (sent_pc - n_pc > worst) worst = sent_pc - n_pc;
        end
    end

    // ── 键盘：busy 为 1 的时候一直有字节等着送，不为 1 就隔一会儿来一个 ──
    logic greedy = 1'b0;
    int   nap = 0;
    always @(posedge clk) if (!rst) begin
        if (valid && ready) begin
            data     <= {1'b1, data[6:0] + 7'd1};
            valid    <= greedy;
            sent_key <= sent_key + 1;
            nap      <= $urandom_range(200_000);
        end else if (!valid) begin
            if (greedy || nap == 0) valid <= 1'b1;
            else                    nap   <= nap - 1;
        end
    end

    task automatic pc_byte(input logic [7:0] b);
        begin
            line_in = 1'b0;
            #(bit_time);
            for (int i = 0; i < 8; i++) begin
                line_in = b[i];
                #(bit_time);
            end
            line_in = 1'b1;
            sent_pc++;                                             // 停止位一开始，芯片那边就算收完了
            #(bit_time);
        end
    endtask

    initial begin
        $timeformat(-3, 2, " ms", 0);
        if (!$value$plusargs("pc=%d", baud)) baud = 38400;
        if (!$value$plusargs("n=%d", total)) total = 400;
        bit_time = 1.0e9 / baud;
        repeat (20) @(posedge clk);
        rst <= 1'b0;
        #(1_000_000.0);
        // 一 电脑不停地传，偶尔有人敲键
        for (int i = 0; i < total; i++) pc_byte({1'b0, 7'(i)});
        // 二 电脑不停地传，键盘那头也一直有字节等着：能插进去多少算多少
        greedy = 1'b1;
        for (int i = 0; i < total; i++) pc_byte({1'b0, 7'(i + total)});
        // 三 电脑那头歇一会儿来一个，键盘不停
        for (int i = 0; i < 50; i++) begin
            #($urandom_range(600_000) * 1.0);
            pc_byte({1'b0, 7'(i + 2 * total)});
        end
        greedy = 1'b0;
        #(3_000_000.0);
        if (n_pc != sent_pc)   $fatal(1, "FAIL  line_merge：电脑送了 %0d 个字节，收到 %0d 个", sent_pc, n_pc);
        if (n_key < sent_key || sent_key < 20) $fatal(1, "FAIL  line_merge：键盘送出 %0d 个字节，收到 %0d 个", sent_key, n_key);
        $display("PASS  line_merge：电脑的 %0d 个字节、键盘的 %0d 个字节都到了，次序都对；最多积压过 %0d 个", n_pc, n_key, worst);
        $finish;
    end
endmodule
