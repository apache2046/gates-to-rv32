// 练习 refactor 的测试台：老版本 ref/guard_old.sv 和你的版本吃同样的随机输入，每个周期比一次全部输出。
// N = 8 的时候，用两份老版本拼成八路当标准
`timescale 1ns/1ps
module tb_refactor;
    parameter  int N    = 4;
    localparam int OLDS = N / 4;
    localparam int CW   = $clog2(N);

    logic          clk = 1'b0, rst = 1'b1, wr = 1'b0, smp_valid = 1'b0;
    logic [CW+1:0] addr = '0;
    logic [7:0]    wdata = '0, smp_data = '0;
    logic [CW-1:0] smp_ch = '0, rd_ch = '0;

    // ── 你的版本 ──
    logic [7:0]    peak;
    logic [N-1:0]  alarm;
    logic          buzz;
    generate
        if (N == 4) begin : g_new
            guard dut (.*);
        end
`ifdef WIDE
        else begin : g_wide
            guard #(.N_CH(N)) dut (.*);
        end
`endif
    endgenerate

    // ── 标准：老版本 ──
    logic [OLDS-1:0][7:0] old_peak;
    logic [N-1:0]         old_alarm;
    logic [OLDS-1:0]      old_buzz;
    for (genvar k = 0; k < OLDS; k++) begin : g_old
        guard_old u_old (
            .clk, .rst,
            .wr(wr && int'(addr[CW-1:0]) / 4 == k), .addr({addr[CW +: 2], addr[1:0]}), .wdata,
            .smp_valid(smp_valid && int'(smp_ch) / 4 == k), .smp_ch(smp_ch[1:0]), .smp_data,
            .rd_ch(rd_ch[1:0]), .peak(old_peak[k]), .alarm(old_alarm[4*k +: 4]), .buzz(old_buzz[k])
        );
    end
    logic [7:0] want_peak;
    assign want_peak = old_peak[int'(rd_ch) / 4];

    always #5 clk = ~clk;

    int rings = 0, both = 0;
    logic last_buzz = 1'b0;

    task automatic look(input int cycle);
        #1;
        if (alarm !== old_alarm || buzz !== |old_buzz || peak !== want_peak) begin
            $display("  第 %0d 个周期开始不一样：", cycle);
            $display("    老版本 alarm=%b buzz=%b peak[%0d]=%0d", old_alarm, |old_buzz, rd_ch, want_peak);
            $display("    你的   alarm=%b buzz=%b peak[%0d]=%0d", alarm, buzz, rd_ch, peak);
            $fatal(1, "FAIL  refactor：N_CH = %0d，和老版本不一样", N);
        end
    endtask

    initial begin
        repeat (2) @(negedge clk);
        rst = 1'b0;
        look(0);
        for (int t = 1; t <= 40000; t++) begin
            @(negedge clk);
            // 上限多半在 80 – 140，下限比它低一些，采样在附近晃：报警、解除、计数都会反复发生
            wr         = ($urandom_range(0, 9) < 3);
            addr[CW +: 2] = ($urandom_range(0, 9) < 6) ? 2'd3 : 2'($urandom_range(0, 2));
            addr[CW-1:0]  = CW'($urandom);
            case (addr[CW +: 2])
                2'd0:    wdata = 8'($urandom_range(80, 140));
                2'd1:    wdata = 8'($urandom_range(40, 100));
                2'd2:    wdata = 8'($urandom_range(0, 5));
                default: wdata = 8'($urandom);
            endcase
            smp_valid = ($urandom_range(0, 9) < 8);
            smp_ch    = ($urandom_range(0, 3) == 0) ? CW'($urandom) : addr[CW-1:0];
            smp_data  = ($urandom_range(0, 1) != 0) ? 8'($urandom) : 8'($urandom_range(60, 160));
            rd_ch     = CW'($urandom);
            if (t % 9000 == 0) rst = 1'b1;              // 中途复位几次
            else               rst = 1'b0;
            if (wr && addr[CW +: 2] == 2'd3 && smp_valid && smp_ch == addr[CW-1:0]) both++;
            look(t);                                     // 组合的那部分：换了 rd_ch，peak 立刻跟着变
            @(posedge clk);
            look(t);
            if (buzz && !last_buzz) rings++;
            last_buzz = buzz;
        end
        if (rings < 200 || both < 200) $fatal(1, "FAIL  refactor：测试台没有测到位，buzz 只响了 %0d 次", rings);
        $display("PASS  refactor：N_CH = %0d，40000 个周期里和老版本一模一样，buzz 响了 %0d 次", N, rings);
        $finish;
    end
endmodule
