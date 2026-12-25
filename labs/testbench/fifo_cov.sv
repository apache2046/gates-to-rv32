// 功能覆盖：贴在 FIFO 的端口上数数，一根线也不驱动。
// 每个“仓”（bin）是一种希望测试碰到的情形，记下它出现过几次、第一次在复位之后的第几个周期。
`timescale 1ns/1ps
module fifo_cov #(
    parameter int DEPTH = 4
) (
    input logic clk,
    input logic rst,
    input logic in_valid,
    input logic in_ready,
    input logic out_valid,
    input logic out_ready
);
    localparam int N = 20;

    int   hits [N];                        // 第 i 个仓碰到过几次
    int   first [N];                       // 第一次碰到是第几个周期
    int   hist [DEPTH + 1];                // 队列里有 k 个数据的周期数
    int   cycle = 0;                       // 第几个周期，从 1 数起
    int   level = 0;                       // 队列里现在有几个：自己按握手数出来，不看 FIFO 内部
    int   pops  = 0;                       // 复位以来读走了几个
    logic push, pop, odd;

    assign push = in_valid && in_ready;
    assign pop  = out_valid && out_ready;
    assign odd  = (pops / DEPTH) % 2 == 1; // 读指针正走在奇数圈（第 1、3、5…圈，从 0 数起）

    function automatic string name(input int i);
        case (i)
            0:  name = "占用：空";
            1:  name = "占用：只剩 1 个";
            2:  name = "占用：中间";
            3:  name = "占用：差 1 个满";
            4:  name = "占用：满";
            5:  name = "动作：只写";
            6:  name = "动作：只读";
            7:  name = "动作：又写又读";
            8:  name = "动作：都不动";
            9:  name = "被挡：满了还想写";
            10: name = "被挡：空了还想读";
            11: name = "角落：满，读走一个";
            12: name = "角落：空，写入一个";
            13: name = "角落：只剩 1 个，又写又读";
            14: name = "角落：差 1 个满，又写又读";
            15: name = "绕圈：满，读指针在偶数圈";
            16: name = "绕圈：满，读指针在奇数圈";
            17: name = "绕圈：空，读指针在偶数圈";
            18: name = "绕圈：空，读指针在奇数圈";
            default: name = "复位：队列里还有数据";
        endcase
    endfunction

    task automatic see(input int i, input logic happened);
        if (happened) begin
            if (hits[i] == 0) first[i] = cycle;
            hits[i]++;
        end
    endtask

    always @(posedge clk) begin
        see(19, rst && level > 0);
        if (rst) begin
            level = 0;
            pops  = 0;
        end else begin
            cycle++;
            if (level <= DEPTH) hist[level]++;
            see(0, level == 0);
            see(1, level == 1);
            see(2, level > 1 && level < DEPTH - 1);
            see(3, level == DEPTH - 1);
            see(4, level == DEPTH);
            see(5, push && !pop);
            see(6, pop && !push);
            see(7, push && pop);
            see(8, !push && !pop);
            see(9,  in_valid && !in_ready);
            see(10, out_ready && !out_valid);
            see(11, level == DEPTH && pop);
            see(12, level == 0 && push);
            see(13, level == 1 && push && pop);
            see(14, level == DEPTH - 1 && push && pop);
            see(15, level == DEPTH && !odd);
            see(16, level == DEPTH &&  odd);
            see(17, level == 0 && !odd);
            see(18, level == 0 &&  odd);
            level += int'(push) - int'(pop);
            pops  += int'(pop);
        end
    end

    function automatic int covered();
        covered = 0;
        for (int i = 0; i < N; i++) if (hits[i] != 0) covered++;
    endfunction

    // 打印整张表。没有碰到过的仓，次数是 0
    task automatic report();
        $display("    次数  首次  情形");
        for (int i = 0; i < N; i++)
            if (hits[i] != 0) $display("  %6d %5d  %s", hits[i], first[i], name(i));
            else              $display("  %6d     -  %s   ← 没有碰到", 0, name(i));
        $display("功能覆盖：%0d / %0d 个仓", covered(), N);
    endtask

    task automatic histogram();
        for (int k = 0; k <= DEPTH; k++) $display("L %0d %0d", k, hist[k]);
    endtask
endmodule
