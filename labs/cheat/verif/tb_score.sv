// valid / ready 接口的测试台：两头随机，中间一个 scoreboard。DUT 可以是 hs_reg、skid、fifo 里的任何一个
`timescale 1ns/1ps
`ifndef DUT
`define DUT fifo
`endif
module tb_score;
    localparam int W = 8;
    logic         clk = 1'b0, rst = 1'b1;
    logic         in_valid = 1'b0, in_ready, out_valid, out_ready = 1'b0;
    logic [W-1:0] in_data = '0, out_data;

    `DUT #(.W(W)) dut (.*);
    always #5 clk = ~clk;

    // ── 激励：用 <= 在上升沿驱动，和设计里的触发器一样，没有竞争 ──
    int in_pct = 50, out_pct = 50;                          // 两头各有百分之几的周期愿意传
    logic drain = 1'b0;                                     // 收尾：不再送新的，只收
    always @(posedge clk) begin
        out_ready <= drain || $urandom_range(99) < out_pct;
        if (rst) in_valid <= 1'b0;
        else if (!in_valid || in_ready) begin               // 空着，或者手上这个本拍被收下：换下一个
            in_valid <= !drain && $urandom_range(99) < in_pct;
            in_data  <= W'($urandom);
        end
    end

    // ── scoreboard：进去的排队记着，出来一个就和队头比 ──
    logic [W-1:0] want [$], head;
    int n_in = 0, n_out = 0, errors = 0;
    always @(posedge clk) if (!rst) begin
        if (out_valid && out_ready) begin                   // 先查出来的，再记进去的：DUT 至少要晚一拍
            n_out <= n_out + 1;
            if (want.size() == 0) fail("凭空多出一个");
            else begin
                head = want.pop_front();
                if (out_data !== head) fail($sformatf("得到 %h，应当是 %h", out_data, head));
            end
        end
        if (in_valid && in_ready) begin
            want.push_back(in_data);
            n_in <= n_in + 1;
        end
    end

    task automatic fail(input string why);
        errors++;
        if (errors <= 3) $display("%0d ns：第 %0d 个：%s", $time, n_out, why);
    endtask

    // ── 覆盖：要紧的情形各出现过几次 ──
    int c_stall = 0, c_empty = 0, c_both = 0;
    always @(posedge clk) if (!rst) begin
        c_stall <= c_stall + int'(in_valid && !in_ready);   // 上游被挡住
        c_empty <= c_empty + int'(!out_valid && out_ready); // 下游在等，却没有数据
        c_both  <= c_both + int'(in_valid && in_ready && out_valid && out_ready);
    end

    // ── 主流程：几种快慢搭配各跑一段，最后收干净 ──
    int mix [4][2] = '{'{50, 50}, '{100, 20}, '{20, 100}, '{100, 100}};
    initial begin
        repeat (2) @(posedge clk);
        rst <= 1'b0;
        for (int i = 0; i < 4; i++) begin
            in_pct  = mix[i][0];
            out_pct = mix[i][1];
            repeat (500) @(posedge clk);
        end
        drain = 1'b1;
        repeat (50) @(posedge clk);
        if (want.size() != 0) fail($sformatf("还有 %0d 个没有出来", want.size()));
        if (n_out == 0 || c_stall == 0 || c_empty == 0 || c_both == 0) fail("有的情形没有测到");
        $display("进 %0d 个，出 %0d 个；挡住 %0d 次，空等 %0d 次，同时进出 %0d 次",
                 n_in, n_out, c_stall, c_empty, c_both);
        if (errors > 0) $fatal(1, "FAIL  tb_score：%0d 处不对", errors);
        $display("PASS  tb_score");
        $finish;
    end
endmodule
