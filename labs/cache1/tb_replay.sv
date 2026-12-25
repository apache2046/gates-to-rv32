// 把一个真实程序的取指轨迹（trace 写出来的文件）原样喂给 cache，数 miss 和周期。
//   +trace=文件   +lat=N：存储器的 latency，从请求被接受到第一个字到，隔 N 个周期；之后每个周期一个字
// 同一个字里连着取的两条 16 位指令算一次：处理器一次取一个字。
`timescale 1ns/1ps
`ifndef DUT
`define DUT icache_dm
`endif
module tb_replay #(
    parameter int LINES = 64,
    parameter int WORDS = 4
);
    logic        clk = 1'b0, rst, req, ready, valid, mem_req, mem_ack, mem_rvalid, miss;
    logic [31:2] addr;
    logic [31:0] rdata, mem_addr, mem_rdata;
    `DUT #(.LINES(LINES), .WORDS(WORDS)) dut (.*);
    always #5 clk = ~clk;

    function automatic logic [31:0] content(input logic [31:2] a);
        content = {a, 2'b00} * 32'h9E37_79B1 ^ 32'h5A5A_0F0F;
    endfunction

    // 存储器：马上接受，过 lat 个周期开始送，一个周期一个字
    int          lat, wait_n, beat;
    logic        busy = 1'b0;
    logic [31:2] line;
    always @(negedge clk) begin
        mem_ack    = 1'b0;
        mem_rvalid = 1'b0;
        mem_rdata  = 'x;
        if (busy) begin
            if (wait_n > 0) wait_n--;
            else begin
                mem_rvalid = 1'b1;
                mem_rdata  = content(line + 30'(beat));
                beat++;
                if (beat == WORDS) busy = 1'b0;
            end
        end else if (mem_req === 1'b1) begin
            mem_ack = 1'b1;
            busy    = 1'b1;
            line    = mem_addr[31:2];
            beat    = 0;
            wait_n  = lat - 1;
        end
    end

    string        path, kind;
    int           f, n, words, misses, cycles, bytes;
    logic [31:0]  pc;
    logic [31:2]  last, want;
    logic         waiting = 1'b0;
    always @(posedge clk) if (!rst) begin
        cycles++;
        if (miss) misses++;
        if (valid && rdata !== content(want)) $fatal(1, "地址 %h 取到 %h，应当是 %h", {want, 2'b00}, rdata, content(want));
        if (valid) waiting = 1'b0;
        if (req && ready) begin
            want = addr;
            waiting = 1'b1;
        end
    end

    initial begin
        if (!$value$plusargs("trace=%s", path)) $fatal(1, "用 +trace=文件 给出轨迹");
        if (!$value$plusargs("lat=%d", lat)) lat = 10;
        f = $fopen(path, "r");
        if (f == 0) $fatal(1, "打不开 %s", path);
        rst = 1'b1; req = 1'b0; addr = '0; mem_ack = 1'b0; mem_rvalid = 1'b0;
        misses = 0; cycles = 0; words = 0; n = 0; last = '1;
        repeat (3) @(negedge clk);
        rst = 1'b0;
        while ($fscanf(f, "%s %h", kind, pc) == 2) begin
            if (kind != "i") begin
                void'($fscanf(f, "%d", bytes));         // 读写的那几行后面还有字节数，跳过
                continue;
            end
            n++;
            if (pc[31:2] == last) continue;
            last = pc[31:2];
            words++;
            @(negedge clk);
            req = 1'b1;
            addr = pc[31:2];
            @(posedge clk);
            while (!ready) @(posedge clk);
        end
        @(negedge clk) req = 1'b0;
        @(posedge clk);
        while (waiting) @(posedge clk);
        $display("%s：%0d 条指令，取 %0d 个字，miss %0d 次，用了 %0d 个周期，每个字平均 %.3f 个", path, n, words, misses, cycles, real'(cycles) / words);
        $finish;
    end
endmodule
