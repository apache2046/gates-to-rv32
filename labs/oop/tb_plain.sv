// 对照组：不用 class，一个 module 写到底。
// 流量的样子、检查的内容、覆盖的定义，都和 tb/ 下的 class 版相同。Icarus 和 Verilator 都能跑。
`timescale 1ns/1ps
module tb_plain;
    localparam int DEPTH = 16;

    logic       clk = 1'b0, rst;
    logic       in_valid, in_ready, out_valid, out_ready;
    logic [7:0] in_data, out_data;

    fifo #(.WIDTH(8), .DEPTH(DEPTH)) dut (.*);
    always #5 clk = ~clk;

    int n = 1000, seed = 1, dummy;
    bit corner;

    // ── 激励：每过一段换一个最大间隔 ──
    function automatic int new_max_gap();
        int r;                                            // 不在这里给初值：这一版 Icarus 会崩溃
        r = $urandom_range(9);
        if (r < 4)      new_max_gap = 0;
        else if (r < 7) new_max_gap = $urandom_range(3, 1);
        else            new_max_gap = $urandom_range(20, 12);
    endfunction

    task automatic push_side();
        int left = 0, max_gap = 0;
        logic [7:0] dice;
        for (int i = 0; i < n; i++) begin
            if (left == 0) begin
                max_gap = new_max_gap();
                left    = $urandom_range(max_gap >= 12 ? 20 : 60, 10);
            end
            left--;
            repeat ($urandom_range(max_gap)) @(negedge clk);
            in_valid = 1'b1;
            in_data  = 8'($urandom);
            dice     = 8'($urandom);
            if (corner && dice[7:6] != 2'b00) in_data = dice[5] ? 8'hFF : 8'h00;
            do @(posedge clk); while (!in_ready);
            @(negedge clk) in_valid = 1'b0;
        end
    endtask

    task automatic pop_side();
        int left = 0, max_gap = 0;
        for (int i = 0; i < n; i++) begin
            if (left == 0) begin
                max_gap = new_max_gap();
                left    = $urandom_range(max_gap >= 12 ? 20 : 60, 10);
            end
            left--;
            repeat ($urandom_range(max_gap)) @(negedge clk);
            out_ready = 1'b1;
            do @(posedge clk); while (!out_valid);
            @(negedge clk) out_ready = 1'b0;
        end
    endtask

    // ── 参考模型和比对 ──
    logic [7:0] model [$];
    logic [7:0] want;
    int         matched = 0, errors = 0;

    task automatic fail_at(input logic [7:0] got);
        errors++;
        if (errors <= 3)
            $display("FAIL  %0t：第 %0d 次读出 %h，应为 %h", $time, matched + errors, got, want);
    endtask

    always @(posedge clk) if (!rst) begin
        if (out_valid && out_ready) begin
            if (model.size() == 0) begin
                errors++;
                $display("FAIL  %0t：第 %0d 次读出 %h，可是写进去的已经全读完了", $time, matched + errors, out_data);
            end else begin
                want = model.pop_front();
                if (out_data !== want) fail_at(out_data);
                else                   matched++;
            end
        end
        if (in_valid && in_ready) model.push_back(in_data);
    end

    // ── 功能覆盖：41 个仓，自己开计数器 ──
    int c_level [4], c_in [3], c_out [3], c_li [4][3], c_lo [4][3], c_io [3][3], c_data [3], c_stall [4];
    int level = 0, stall = 0, hit = 0, total = 0;
    int l, i, o;

    always @(posedge clk) if (!rst) begin
        l = (level == 0) ? 0 : (level <= 7) ? 1 : (level <= 15) ? 2 : 3;
        i = !in_valid  ? 0 : in_ready  ? 1 : 2;           // 空闲、写入、被挡住
        o = !out_valid ? 0 : out_ready ? 1 : 2;           // 空闲、读出、没人取
        c_level[l]++; c_in[i]++; c_out[o]++;
        c_li[l][i]++; c_lo[l][o]++; c_io[i][o]++;
        if (i == 1) c_data[in_data == 8'h00 ? 0 : in_data == 8'hFF ? 1 : 2]++;
        if (o == 2) stall++;
        else if (stall > 0) begin
            c_stall[stall == 1 ? 0 : stall <= 4 ? 1 : stall <= 11 ? 2 : 3]++;
            stall = 0;
        end
        level += int'(i == 1) - int'(o == 1);
    end

    task automatic count(input int c);
        total++;
        if (c > 0) hit++;
    endtask

    task automatic report_cov();
        for (int a = 0; a < 4; a++) begin count(c_level[a]); count(c_stall[a]); end
        for (int a = 0; a < 3; a++) begin count(c_in[a]); count(c_out[a]); count(c_data[a]); end
        for (int a = 0; a < 4; a++)
            for (int b = 0; b < 3; b++) begin             // 不可能的组合不算
                if (!(a == 3 && b == 1) && !(a != 3 && b == 2)) count(c_li[a][b]);
                if ((a == 0) == (b == 0))                       count(c_lo[a][b]);
            end
        for (int a = 0; a < 3; a++) for (int b = 0; b < 3; b++) count(c_io[a][b]);
        $display("plain：对上 %0d 笔，错 %0d 处，覆盖 %0d / %0d 个仓", matched, errors, hit, total);
    endtask

    // ── 流程 ──
    initial begin
        void'($value$plusargs("n=%d", n));
        void'($value$plusargs("seed=%d", seed));
        corner = $test$plusargs("corner") != 0;
        dummy  = $urandom(seed);
        rst = 1'b1; in_valid = 1'b0; in_data = 8'h00; out_ready = 1'b0;
        repeat (3) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        fork
            push_side();
            pop_side();
        join_none
        fork
            wait (matched >= n || errors > 0);
            begin
                repeat (60 * n + 1000) @(posedge clk);
                errors++;
                $display("FAIL  %0t：等了太久，只对上 %0d 笔", $time, matched);
            end
        join_any
        report_cov();
        if (errors != 0) $fatal(1, "FAIL  tb_plain");
        $display("PASS  tb_plain");
        $finish;
    end
endmodule
