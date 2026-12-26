`timescale 1ns / 1ps
// 两台水波机共用的测试台。题目在 +cases=文件 里，由 hw.py 出题，最短几步由 lee.py 算好。
// 每道题查三件事：说走得到还是走不到，对不对；报出来的路是不是真的连着、没有踩到墙；是不是最短。
// 一格一格的那台再查一件：用掉的周期有没有多到像是把有的格子看了不止一遍。
module tb_lee;
    parameter int W   = 16;
    parameter int H   = 12;
    parameter int Q   = 256;
    parameter bit ROW = 1;                     // 1：lee_row，0：lee_queue
    localparam int N  = 2 * W;
    localparam int A  = W * H;
    localparam int XW = $clog2(N);
    localparam int YW = $clog2(H);
    localparam int AW = $clog2(2 * A);

    logic clk = 0, rst = 1;
    always #5 clk = ~clk;

    logic          start = 0, map_we = 0;
    logic [YW-1:0] map_y = 0;
    logic [N-1:0]  map_row = 0;
    logic [AW-1:0] map_a = 0;
    logic          map_bit = 0;
    int            sy, sx, dy, dx;
    wire           busy, done, found, step, full;
    int            py, px;                     // 路上的一格：第几行，字里第几位

    generate
        if (ROW) begin : g_row
            logic [YW-1:0] at_y;
            logic [XW-1:0] at_x;
            lee_row #(.W(W), .H(H)) dut (
                .clk, .rst, .map_we, .map_y, .map_wall(map_row), .start,
                .src_y(YW'(sy)), .src_x(XW'(sx)), .dst_y(YW'(dy)), .dst_x(XW'(dx)),
                .busy, .done, .found, .step, .at_y, .at_x);
            assign full = 1'b0;
            always_comb begin
                py = int'(at_y);
                px = int'(at_x);
            end
        end else begin : g_queue
            logic [AW-1:0] at;
            lee_queue #(.W(W), .H(H), .Q(Q)) dut (
                .clk, .rst, .map_we, .map_a, .map_wall(map_bit), .start,
                .src(AW'(code(sy, sx))), .dst(AW'(code(dy, dx))),
                .busy, .done, .found, .step, .at, .full);
            always_comb begin
                py = (int'(at) % A) / W;
                px = (int'(at) % A) % W + ((int'(at) >= A) ? W : 0);
            end
        end
    endgenerate

    function automatic int code(input int y, input int x);        // 行和位 -> 格子的编号
        code = (x >= W) ? A + y * W + x - W : y * W + x;
    endfunction

    logic [N-1:0] rows [H];
    int fd, n, got, want, cells, ly, lx, len, cyc, total, most, bad, k, y, x;

    task automatic load;                       // 把一张地图装进去：一次一行，或者一次一格
        for (int r = 0; r < H; r++)
            for (int i = 0; i < (ROW ? 1 : N); i++) begin
                @(negedge clk);
                map_we  = 1;
                map_y   = YW'(r);
                map_row = rows[r];
                map_a   = AW'(code(r, i));
                map_bit = rows[r][i];
            end
        @(negedge clk) map_we = 0;
    endtask

    task automatic fail(input string why);
        bad++;
        if (bad <= 3) $display("  第 %0d 题：%s", k, why);
    endtask

    function automatic bit near(input int y0, input int x0, input int y1, input int x1);
        int s0, s1, c0, c1;
        s0 = x0 / W;  c0 = x0 % W;
        s1 = x1 / W;  c1 = x1 % W;
        if (s0 != s1)      near = y0 == y1 && c0 == c1;                      // 换面：正下方那一格
        else if (y0 == y1) near = c0 - c1 == 1 || c1 - c0 == 1;
        else               near = c0 == c1 && (y0 - y1 == 1 || y1 - y0 == 1);
    endfunction

    string name, who;
    initial begin
        if (ROW) who = "lee_row";
        else     who = "lee_queue";
        if (!$value$plusargs("cases=%s", name)) name = "build/cases.txt";
        fd = $fopen(name, "r");
        if (fd == 0) $fatal(1, "打不开 %s", name);
        got = $fscanf(fd, "%d", n);
        repeat (3) @(negedge clk);
        rst = 0;
        for (k = 1; k <= n; k++) begin
            for (int r = 0; r < H; r++) got = $fscanf(fd, "%h", rows[r]);
            got = $fscanf(fd, "%d %d %d %d %d %d", sy, sx, dy, dx, want, cells);
            load();
            start = 1;
            @(negedge clk) start = 0;
            len = -1;
            cyc = 0;
            ly  = dy;
            lx  = dx;
            forever begin
                if (step) begin
                    len++;
                    if (rows[py][px]) fail($sformatf("路踩到墙上了，在第 %0d 行第 %0d 位", py, px));
                    if (len == 0 ? (py != dy || px != dx) : !near(ly, lx, py, px))
                        fail($sformatf("路在第 %0d 步断了", len));
                    ly = py;
                    lx = px;
                end
                if (done) break;
                cyc++;
                if (cyc > 40 * A + 200 || len > 2 * A) begin
                    fail("走不完，停不下来");
                    break;
                end
                @(negedge clk);
            end
            total += cyc;
            if (cyc > most) most = cyc;
            if (full) fail("队列满了");
            if (found && want < 0) fail("明明走不到，它说找到了");
            else if (!found && want >= 0) fail("明明走得到，它说走不到");
            else if (want >= 0 && (ly != sy || lx != sx)) fail("路没有回到起点");
            else if (want >= 0 && len != want) fail($sformatf("最短 %0d 步，它走了 %0d 步", want, len));
            if (!ROW && cyc > 2 * A + 7 * cells + 7 * (want > 0 ? want : 0) + 8)
                fail($sformatf("能到的只有 %0d 格，用了 %0d 个周期：有的格子看了不止一遍", cells, cyc));
            if (busy) begin                    // 停不下来的那种错：复位再做下一题
                rst = 1;
                @(negedge clk) rst = 0;
            end
            @(negedge clk);
        end
        if (bad != 0) begin
            $display("FAIL  %s：%0d 道题，%0d 处不对", who, n, bad);
            $fatal(1);
        end
        $display("PASS  %s：%0d 道题全对，一共 %0d 个周期，最长的一题 %0d 个", who, n, total, most);
        $finish;
    end
endmodule
