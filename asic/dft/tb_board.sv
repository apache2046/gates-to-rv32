// 一块焊好的板子：芯片 A 的四个输出引脚，经过四根走线接到芯片 B 的四个输入引脚。
// 只用两颗芯片的边界扫描单元，不管芯片里面是什么，就能查出哪根线断了、哪两根连锡了
`timescale 1ns/1ps
module tb_board;
    localparam int N = 4;

    logic tck = 1'b0, capture = 1'b0, shift = 1'b0, update = 1'b0, extest = 1'b0, tdi = 1'b0, tdo;
    logic [N-1:0] a_pin, b_pin;                      // 走线的两头
    logic [N:0]   a_so, b_so;                        // 扫描路径：tdi → A 的四个单元 → B 的四个单元 → tdo

    assign a_so[0] = tdi;
    assign b_so[0] = a_so[N];
    assign tdo     = b_so[N];
    for (genvar i = 0; i < N; i++) begin : cells
        bscell u_a (.tck(tck), .capture(capture), .shift(shift), .update(update), .mode(extest),
                    .si(a_so[i]), .so(a_so[i+1]), .din(1'b0), .dout(a_pin[i]));
        bscell u_b (.tck(tck), .capture(capture), .shift(shift), .update(update), .mode(1'b0),
                    .si(b_so[i]), .so(b_so[i+1]), .din(b_pin[i]), .dout());
    end

    // ── 焊接的毛病。连锡的两根线，只要有一头拉低，两头都低 ──
    int   fault = 0;
    logic joined;
    assign joined = a_pin[1] & a_pin[2];
    always_comb begin
        b_pin = a_pin;
        if (fault == 1) b_pin[3] = 1'b1;             // 第 3 根断了：B 这一头悬空，被片内的上拉电阻拉成 1
        if (fault == 2) b_pin[2:1] = {2{joined}};    // 第 1、2 根连锡
    end

    always #5 tck = ~tck;

    // 移 2N 位：把 drive 送进 A 的输出级，同时把 B 上次抄到的值取出来
    task automatic scan(input logic [N-1:0] drive, output logic [N-1:0] seen);
        logic [2*N-1:0] sent, back;
        logic [N-1:0]   steady;
        sent   = {{N{1'b0}}, drive};
        steady = a_pin;
        for (int i = 2 * N - 1; i >= 0; i--) begin
            @(negedge tck);
            if (extest && a_pin !== steady) begin    // 别的芯片正接在这些引脚上，移位的时候不许乱跳
                $display("FAIL  board：移位途中，A 的引脚从 %b 变成了 %b", steady, a_pin);
                $fatal(1, "引脚在移位时跳动");
            end
            shift = 1'b1; tdi = sent[i];
            back[i] = tdo;
        end
        @(negedge tck) shift = 1'b0; update = 1'b1;
        @(negedge tck) update = 1'b0; capture = 1'b1;
        @(negedge tck) capture = 1'b0;
        seen = back[2*N-1:N];
    endtask

    // 每根线一个编号，按位送过去；再把每一位取反送一遍，免得某个编号碰巧和毛病长得一样
    localparam int BITS = 3;
    logic [BITS-1:0] id [N];
    logic [N-1:0]    drive [2*BITS], seen, unused;
    logic [2*BITS-1:0] sent_word [N], got_word [N];
    int bad;

    task automatic test_board(input string name);
        bad = 0;
        for (int k = 0; k <= 2 * BITS; k++) begin
            scan(k < 2 * BITS ? drive[k] : '0, seen);
            if (k > 0) for (int i = 0; i < N; i++) got_word[i][k-1] = seen[i];
        end
        $display("%s", name);
        for (int i = 0; i < N; i++) begin
            if (got_word[i] !== sent_word[i]) begin
                bad = bad + 1;
                $display("      第 %0d 根：送出 %b，收到 %b", i, sent_word[i], got_word[i]);
                if (&got_word[i]) $display("      第 %0d 根不管送什么都收到 1：断了", i);
            end
        end
        for (int i = 0; i < N; i++)
            for (int j = i + 1; j < N; j++)
                if (got_word[i] !== sent_word[i] && got_word[i] === got_word[j]
                    && got_word[i] === (sent_word[i] & sent_word[j]))
                    $display("      第 %0d、%0d 根收到的一样，正好是两边相与：连锡", i, j);
        if (bad == 0) $display("      四根线都通，也没有互相碰上");
    endtask

    initial begin
        $dumpfile("build/board.vcd");
        $dumpvars(0, tb_board);
        for (int i = 0; i < N; i++) begin
            id[i] = BITS'(i + 1);                    // 1、2、3、4：不用全 0，也不用全 1
            sent_word[i] = {~id[i], id[i]};
            for (int k = 0; k < 2 * BITS; k++) drive[k][i] = sent_word[i][k];
        end
        scan('0, unused);
        extest = 1'b1;
        fault = 0; test_board("板子 1");
        if (bad != 0) $fatal(1, "把好板子判成了坏的");
        fault = 1; test_board("板子 2");
        if (bad != 1) $fatal(1, "没有查出断线");
        fault = 2; test_board("板子 3");
        if (bad != 2) $fatal(1, "没有查出连锡");
        $display("PASS  board：好板子放行，断线和连锡都指出了是哪一根");
        $finish;
    end
endmodule
