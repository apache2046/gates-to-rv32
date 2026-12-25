// 练习 ram_ecc 的测试台：先走几步固定的，再随机读写，中途不断把存着的某一位翻过来
`timescale 1ns/1ps
module tb_ram_ecc;
    localparam int CELLS = 16;                  // 只用前 16 个单元，好让同一个单元反复被碰到

    logic        clk = 1'b0, rst;
    logic        req, ready, bad;
    logic [3:0]  wstrb;
    logic [7:0]  addr;
    logic [31:0] wdata, rdata;

    ram_ecc dut (.clk, .rst, .req, .ready, .wstrb, .addr, .wdata, .rdata, .bad);

    logic [31:0] model [CELLS];
    logic        hurt [CELLS];                  // 这个单元里已经有一位是翻过的，别再翻第二位
    int          reads = 0, parts = 0, hits = 0;
    logic        early = 1'b0;                  // 只写几个字节之后，ready 没有低下来

    always #5 clk = ~clk;

    // 一次访问。进来和出去都在下降沿之后，所以接连调用就是一个周期接一个周期，中间不歇。
    // 只写几个字节之后，ready 应当正好低一个周期；其余时候都不许低
    task automatic go(input logic [3:0] s, input int a, input logic [31:0] w);
        req = 1'b1; wstrb = s; addr = 8'(a); wdata = w;
        #1;
        if (!ready) $fatal(1, "ram_ecc：前面是读，或者写整个字，ready 不该低下来");
        @(negedge clk);
        req = 1'b0;
        #1;
        if (s != 4'b0000) begin
            for (int i = 0; i < 4; i++) if (s[i]) model[a][8*i +: 8] = w[8*i +: 8];
            hurt[a] = 1'b0;
        end
        if (s != 4'b0000 && s != 4'b1111) begin
            parts++;
            if (ready) early = 1'b1;                        // 先记着：写坏了数据更要紧，那个先报
            // 写回去的那个周期，外面照样可能有人举着 req，不许被它打扰
            req = 1'b1; wstrb = 4'b1111; addr = 8'(a) ^ 8'd1; wdata = 32'hdead_beef;
            @(negedge clk);
            req = 1'b0;
            #1;
            if (!ready) $fatal(1, "ram_ecc：ready 低了不止一个周期");
        end
    endtask

    task automatic read(input int a, input string when);
        go(4'b0000, a, 32'hxxxx_xxxx);
        reads++;
        if (rdata !== model[a] || bad !== 1'b0)
            $fatal(1, "ram_ecc：%s，读 %0d 号单元得到 %h（bad=%b），应当是 %h", when, a, rdata, bad, model[a]);
        if (early) $fatal(1, "ram_ecc：只写几个字节，紧接着的那个周期 ready 应当是 0，留给写回去");
    endtask

    task automatic hit(input int a, input int b);           // 一颗粒子
        dut.mem[a] = dut.mem[a] ^ (39'd1 << b);
        hurt[a] = 1'b1;
        hits++;
    endtask

    initial begin
        $dumpfile("build/ram_ecc.vcd");
        $dumpvars(0, tb_ram_ecc);
        rst = 1'b1; req = 1'b0; wstrb = 4'b0000; addr = 8'd0; wdata = 32'd0;
        repeat (2) @(negedge clk);
        rst = 1'b0;
        for (int a = 0; a < CELLS; a++) go(4'b1111, a, 32'h1111_1111 * a);

        go(4'b1111, 5, 32'h1122_3344);
        read(5, "写了整个字");
        go(4'b0010, 5, 32'hffff_aaff);
        read(5, "只写了字节 1");
        go(4'b1001, 5, 32'h77ff_ff88);
        read(5, "只写了字节 0 和 3");
        read(4, "刚才写的是 5 号单元");
        hit(5, 35);                                         // 35 号坐的是数据的第 28 位
        read(5, "有一位被翻过");
        go(4'b0001, 5, 32'h0000_0099);
        read(5, "单元里原来就错了一位，又只写了字节 0");

        for (int n = 0; n < 6000; n++) begin
            int a, b;
            if ($urandom_range(3) == 0) @(negedge clk);     // 偶尔歇一个周期
            a = $urandom_range(CELLS - 1);
            b = $urandom_range(38);
            if ($urandom_range(2) == 0 && !hurt[a]) hit(a, b);
            a = $urandom_range(CELLS - 1);
            case ($urandom_range(3))
                0:       go(4'b1111, a, $urandom);
                1:       go(4'($urandom_range(14, 1)), a, $urandom);
                default: read(a, "随机读写");
            endcase
        end
        for (int a = 0; a < CELLS; a++) read(a, "最后核对");
        $display("PASS  ram_ecc：翻过 %0d 次，只写几个字节 %0d 次，读 %0d 次全对", hits, parts, reads);
        $finish;
    end
endmodule
