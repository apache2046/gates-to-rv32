`timescale 1ns/1ps
// 对齐单元的测试台。存储器里长短指令随机地排，对齐单元从头切起，平均每 8 条跳到别处去一次。
// 核对每条指令的地址和内容。先全速跑一遍，数周期；再让两头都随机停顿，跑一遍。
// 跳到哪里、隔几条跳一次，都在开头定好：换一份设计，做的是完全相同的事，周期数才能比。
module tb_align;
    localparam int HALVES = 4096, COUNT = 4000, SEGS = 2 * COUNT;
    logic clk = 1'b0, rst = 1'b1;
    always #5 clk = ~clk;

    logic [15:0] mem [HALVES + 2];
    int          start [HALVES], n_start = 0;       // 每条指令从第几个半字开始
    int          seg_at [SEGS], seg_len [SEGS];     // 每一段：从第几个半字开始，连着执行几条

    logic        jump = 1'b0, in_valid, in_ready, out_valid, out_ready = 1'b0;
    logic [31:0] target = 32'd0, in_word, out_insn, out_pc;
    align dut (.*);

    // 上游：地址 word 上的字，keep 决定这个周期给不给
    int   word = 0;
    logic keep = 1'b1;
    assign in_valid = keep && !jump && !rst;
    assign in_word  = {mem[(2 * word + 1) % HALVES], mem[(2 * word) % HALVES]};
    always @(posedge clk) begin
        if (jump)                      word <= int'(target >> 2);
        else if (in_valid && in_ready) word <= word + 1;
    end

    int at = 0, got = 0, jumps = 0, odd = 0, split = 0, cycles = 0, until_jump = 0, k = 0;

    task automatic wrong(input string what, input logic [31:0] is, input logic [31:0] want);
        $display("FAIL  align：第 %0d 条指令的%s是 %h，应当是 %h", got, what, is, want);
        $fatal(1);
    endtask

    task automatic run(input int p_in, input int p_out);            // 两头各有百分之几的可能准备好
        got = 0; jumps = 0; odd = 0; split = 0; cycles = 0; until_jump = 0;
        while (got < COUNT) begin
            @(negedge clk);
            keep      = ($urandom % 100 < p_in);
            out_ready = ($urandom % 100 < p_out);
            jump      = 1'b0;
            if (until_jump == 0) begin                              // 跳到下一段
                jump       = 1'b1;
                at         = seg_at[jumps];
                target     = 32'(2 * at);
                until_jump = seg_len[jumps];
                jumps++;
                if (target[1]) begin
                    odd++;
                    if (mem[at][1:0] == 2'b11) split++;             // 那里是一条横跨两个字的指令：非等下一个字不可
                end
            end
            #1;
            if (!jump && out_valid && out_ready) begin
                if (out_pc !== 32'(2 * at)) wrong("地址", out_pc, 32'(2 * at));
                if (mem[at][1:0] == 2'b11) begin
                    if (out_insn !== {mem[at + 1], mem[at]}) wrong("内容", out_insn, {mem[at + 1], mem[at]});
                    at += 2;
                end else begin
                    if (out_insn !== {16'd0, mem[at]}) wrong("内容", out_insn, {16'd0, mem[at]});
                    at += 1;
                end
                got++;
                until_jump--;
            end
            cycles++;
            if (cycles > 40 * COUNT) begin
                $display("FAIL  align：停住了，只切出 %0d 条", got);
                $fatal(1);
            end
        end
    endtask

    initial begin
        $dumpfile("build/align.vcd");
        $dumpvars(0, tb_align);
        while (k < HALVES) begin                                    // 六成是 16 位的
            start[n_start] = k;
            n_start++;
            mem[k] = 16'($urandom);
            if ($urandom % 10 < 6) begin
                mem[k][1:0] = 2'($urandom % 3);
                k += 1;
            end else begin
                mem[k][1:0] = 2'b11;
                mem[k + 1]  = 16'($urandom);
                k += 2;
            end
        end
        for (int s = 0; s < SEGS; s++) begin
            seg_at[s]  = start[$urandom % (n_start - 40)];
            seg_len[s] = 1 + $urandom % 15;
        end
        repeat (2) @(negedge clk);
        rst = 1'b0;
        run(100, 100);
        $dumpoff;
        $display("全速：%0d 条指令，跳转 %0d 次（其中 %0d 次跳到一个字的后半），用了 %0d 个周期；最少要 %0d 个", got, jumps, odd, cycles, got + jumps + split);
        run(70, 70);
        $display("PASS  align：两头随机停顿，又对了 %0d 条", got);
        $finish;
    end
endmodule
