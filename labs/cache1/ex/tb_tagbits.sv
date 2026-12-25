// 练习 tagbits 的测试台：按 pick 给的地址取指，核对每个字。cache 用哪一份由 judge_tagbits.py 决定
`timescale 1ns/1ps
module tb_tagbits;
    logic        clk = 1'b0, rst, req, ready, valid, mem_req, mem_ack, mem_rvalid, miss;
    logic [31:2] addr, want;
    logic [31:0] rdata, mem_addr, mem_rdata;
    int          i, count, wait_n, beat, answered;
    logic        busy = 1'b0, waiting = 1'b0;
    logic [31:2] line, pick;

    tagbits   gen (.i(i), .count(count), .pick(pick));
    icache_dm #(.LINES(64), .WORDS(4)) dut (.*);
    always #5 clk = ~clk;

    function automatic logic [31:0] content(input logic [31:2] a);
        content = {a, 2'b00} * 32'h9E37_79B1 ^ 32'h5A5A_0F0F;
    endfunction

    // 存储器：等 2 个周期，然后一个周期一个字
    always @(negedge clk) begin
        mem_ack = 1'b0; mem_rvalid = 1'b0; mem_rdata = 'x;
        if (busy) begin
            if (wait_n > 0) wait_n--;
            else begin
                mem_rvalid = 1'b1; mem_rdata = content(line + 30'(beat)); beat++;
                if (beat == 4) busy = 1'b0;
            end
        end else if (mem_req === 1'b1) begin
            mem_ack = 1'b1; busy = 1'b1; line = mem_addr[31:2]; beat = 0; wait_n = 1;
        end
    end

    always @(posedge clk) if (!rst) begin
        if (valid) begin
            if (rdata !== content(want)) $fatal(1, "第 %0d 次取地址 %h，得到的不是存储器里的字", answered, {want, 2'b00});
            answered++; waiting = 1'b0;
        end
        if (req && ready) begin want = addr; waiting = 1'b1; end
    end

    initial begin
        rst = 1'b1; req = 1'b0; addr = '0; i = 0; mem_ack = 1'b0; mem_rvalid = 1'b0; answered = 0;
        repeat (3) @(negedge clk);
        rst = 1'b0;
        if (count < 1 || count > 200) $fatal(1, "count 是 %0d，应当在 1 到 200 之间", count);
        for (int k = 0; k < count; k++) begin
            i = k;
            #1;
            @(negedge clk) req = 1'b1; addr = pick;
            @(posedge clk);
            while (!ready) @(posedge clk);
        end
        @(negedge clk) req = 1'b0;
        @(posedge clk);
        while (waiting) @(posedge clk);
        $display("PASS  tagbits：%0d 次取指全对", count);
        $finish;
    end
endmodule
