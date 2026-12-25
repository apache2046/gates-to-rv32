// arb 的测试台：5 家的固定优先级、5 家的 round-robin、3 家的 round-robin 各一份，逐周期和参考模型核对。
// 参考模型用 for 从“上次那一家的下一家”开始找，写法和常见的答案不同，不会犯一样的错
`timescale 1ns/1ps
module arb_check #(
    parameter int N = 4, parameter bit RR = 1'b1
) (
    input  logic clk, rst, ready,
    input  logic [31:0] dice,
    output int   errors, served, waited
);
    logic [N-1:0] req = '0, grant, right;
    arb #(.N(N), .RR(RR)) dut (.*);

    int last = N - 1;                    // 上次用掉授权的是哪一家
    int held = -1;                       // 授权发出去还没被用掉的那一家；−1 表示没有
    int want;                            // 这个周期应当给谁；−1 表示没有人请求
    int age [N];

    function automatic int choose();
        int i;
        choose = held;
        for (int k = 1; k <= N && choose < 0; k++) begin
            i = RR ? (last + k) % N : k - 1;
            if (req[i]) choose = i;
        end
    endfunction

    always @(posedge clk) begin
        want = choose();
        if (rst) begin
            last = N - 1;
            held = -1;
            req <= '0;
            for (int i = 0; i < N; i++) age[i] = 0;
        end else begin
            // 没有请求的，随机拉高；刚用掉授权的，随机决定要不要马上再来一次；其余的保持
            for (int i = 0; i < N; i++)
                if (!req[i] || (ready && want == i)) req[i] <= dice[i] | dice[i + 8];
            if (want >= 0 && ready) begin
                for (int i = 0; i < N; i++) if (req[i]) age[i]++;
                if (age[want] > waited) waited = age[want];
                age[want] = 0;
                last = want;
                held = -1;
                served++;
            end else held = want;
        end
    end

    always @(negedge clk) if (!rst) begin
        want  = choose();
        right = (want < 0) ? '0 : N'(1) << want;
        if (grant !== right) begin
            if (errors < 3) $display("  %0t ns（N = %0d，RR = %b）：req = %b，上次用掉授权的是 %0d 号%s。grant 应当是 %b，得到 %b",
                                     $time, N, RR, req, last, held >= 0 ? $sformatf("，授权还压在 %0d 号手里", held) : "", right, grant);
            errors++;
        end
    end
    initial begin
        errors = 0;  served = 0;  waited = 0;
    end
endmodule

module tb_arb;
    logic        clk = 1'b0, rst = 1'b1, ready = 1'b0;
    logic [31:0] dice = '0;
    int          e0, s0, w0, e1, s1, w1, e2, s2, w2;

    arb_check #(.N(5), .RR(1'b0)) c0 (.*, .errors(e0), .served(s0), .waited(w0));
    arb_check #(.N(5), .RR(1'b1)) c1 (.*, .errors(e1), .served(s1), .waited(w1));
    arb_check #(.N(3), .RR(1'b1)) c2 (.*, .errors(e2), .served(s2), .waited(w2));

    always #5 clk = ~clk;

    initial begin
        $timeformat(-9, 0, "", 0);
        $dumpfile("build/arb.vcd");
        $dumpvars(0, tb_arb);
        repeat (2) @(negedge clk);
        rst <= 1'b0;
        for (int i = 0; i < 4000; i++) begin
            #1;                          // 在下降沿之后一点改，和上面的核对错开
            ready <= (i / 500) % 2 ? 1'($urandom) : 1'b1;
            dice  <= (i / 250) % 2 ? $urandom & $urandom & $urandom : $urandom;   // 忙和闲交替
            @(negedge clk);
        end
        if (e0 + e1 + e2 != 0) begin
            $display("FAIL  arb：%0d 个周期不对", e0 + e1 + e2);
            $fatal(1);
        end
        $display("PASS  arb：固定优先级服务了 %0d 次，等得最久的一次，前面让别人用了 %0d 次", s0, w0 - 1);
        $display("      round-robin 的两份服务了 %0d 次和 %0d 次，等得最久的一次，前面让别人用了 %0d 次和 %0d 次", s1, s2, w1 - 1, w2 - 1);
        $finish;
    end
endmodule
