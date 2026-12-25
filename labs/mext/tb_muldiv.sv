`timescale 1ns/1ps
// 乘除单元 cpu/sys/rtl/muldiv.sv 的测试台。它像流水线的 X 段那样使用这个部件：
//   逐位算的一路：start 一直举着，等 done；取走结果的那个周期给 take；中途可能被 kill 作废
//   流水线乘法：  mul_go 给一个周期，下一个周期看 mul_result；可以一条接一条
// 两份一起测：u1 带流水线乘法器（FAST = 1），u0 不带，乘法也逐位算。
//   +time        不做随机测试，只量各种操作数各要几个周期
module tb_muldiv;
    logic        clk = 1'b0, rst = 1'b1;
    always #5 clk = ~clk;

    logic [2:0]  op = 3'd0;
    logic [31:0] a = 32'd0, b = 32'd0;
    logic [1:0]  start = 2'b00, take = 2'b00, done;
    logic        kill = 1'b0, mul_go = 1'b0;
    logic [31:0] result [2], fast_y, slow_y;
    muldiv #(.FAST(1'b0)) u0 (.clk, .rst, .op, .a, .b, .start(start[0]), .take(take[0]), .kill, .done(done[0]), .result(result[0]),
                              .mul_go(1'b0), .mul_result(slow_y));
    muldiv #(.FAST(1'b1)) u1 (.clk, .rst, .op, .a, .b, .start(start[1]), .take(take[1]), .kill, .done(done[1]), .result(result[1]),
                              .mul_go, .mul_result(fast_y));

    string NAME [8] = '{"mul", "mulh", "mulhsu", "mulhu", "div", "divu", "rem", "remu"};
    localparam logic [31:0] CORNER [8] = '{32'd0, 32'd1, 32'hFFFF_FFFF, 32'h7FFF_FFFF, 32'h8000_0000, 32'd7, 32'hFFFF_FFF9, 32'h0001_0000};

    // 标准答案：用语言自带的运算，除以 0 照手册的表写死
    function automatic logic [31:0] model(input logic [2:0] k, input logic [31:0] x, input logic [31:0] y);
        logic signed [63:0] sx, sy, ux, uy, p;                      // 都放宽到 64 位有符号数，不必再操心符号
        sx = {{32{x[31]}}, x};
        sy = {{32{y[31]}}, y};
        ux = {32'd0, x};
        uy = {32'd0, y};
        case (k)
            3'd0, 3'd1: p = sx * sy;
            3'd2:       p = sx * uy;
            3'd3:       p = ux * uy;
            3'd4:       p = (y == 32'd0) ? -64'sd1 : sx / sy;       // -2³¹ ÷ -1 在 64 位里不溢出，低 32 位正是规定的那个数
            3'd5:       p = (y == 32'd0) ? -64'sd1 : ux / uy;
            3'd6:       p = (y == 32'd0) ? sx : sx % sy;
            default:    p = (y == 32'd0) ? ux : ux % uy;
        endcase
        model = (k == 3'd1 || k == 3'd2 || k == 3'd3) ? p[63:32] : p[31:0];
    endfunction

    int n_done = 0, n_kill = 0, cycles;

    task automatic wrong(input string who, input logic [31:0] got, input logic [31:0] want);
        $display("FAIL  %s：%s %h, %h 得到 %h，应当是 %h", who, NAME[op], a, b, got, want);
        $fatal(1);
    endtask

    // 逐位算的一路：第 u 份，做完一次运算，数出它占住 X 段几个周期
    task automatic slow(input int u, input logic [2:0] k, input logic [31:0] x, input logic [31:0] y, input int kill_at);
        op = k; a = x; b = y;
        start[u] = 1'b1;
        cycles = 1;
        #1;
        while (!done[u]) begin
            if (kill_at != 0 && cycles == kill_at) begin        // flush：这条不要了，下个周期 X 段就是别人
                kill = 1'b1;
                @(negedge clk);
                kill = 1'b0;
                start[u] = 1'b0;
                n_kill++;
                return;
            end
            @(negedge clk);
            #1;
            cycles++;
            if (cycles > 60) begin
                $display("FAIL  u%0d：%s %h, %h 等了 60 个周期还没有 done", u, NAME[op], a, b);
                $fatal(1);
            end
        end
        repeat ($urandom % 3) @(negedge clk);                   // M 段没空时，结果要一直摆着
        #1;
        if (result[u] !== model(k, x, y)) wrong(u == 1 ? "逐位除法" : "逐位乘除", result[u], model(k, x, y));
        take[u] = 1'b1;
        @(negedge clk);
        take[u]  = 1'b0;
        start[u] = 1'b0;
        n_done++;
    endtask

    // 流水线乘法：一条接一条，每个周期进一条
    logic [31:0] want_q = 32'd0;
    task automatic fast(input logic [2:0] k, input logic [31:0] x, input logic [31:0] y, input logic check);
        op = k; a = x; b = y;
        mul_go = 1'b1;
        #1;
        if (check && fast_y !== want_q) begin
            $display("FAIL  流水线乘法：上一条得到 %h，应当是 %h（这一条是 %s %h, %h）", fast_y, want_q, NAME[op], a, b);
            $fatal(1);
        end
        want_q = model(k, x, y);
        @(negedge clk);
        mul_go = 1'b0;
        n_done++;
    endtask

    function automatic logic [31:0] pick();
        case ($urandom % 4)
            0:       pick = CORNER[$urandom % 8];
            1:       pick = $urandom >> ($urandom % 32);        // 各种长短的正数
            2:       pick = ~($urandom >> ($urandom % 32));     // 各种长短的负数
            default: pick = $urandom;
        endcase
    endfunction

    initial begin
`ifndef NOWAVE
        $dumpfile("build/muldiv.vcd");
        $dumpvars(0, tb_muldiv);
`endif
        repeat (2) @(negedge clk);
        rst = 1'b0;
        if ($test$plusargs("time")) begin
            for (int i = 0; i <= 32; i++) begin                 // 被除数从 0 位长到 32 位，除数固定是 3
                slow(1, 3'd5, (i == 0) ? 32'd0 : 32'hFFFF_FFFF >> (32 - i), 32'd3, 0);
                $display("TIME divu %0d %0d", i, cycles);
            end
            slow(1, 3'd5, 32'hFFFF_FFFF, 32'd0, 0);
            $display("TIME zero 32 %0d", cycles);
            slow(0, 3'd0, 32'd3, 32'd5, 0);
            $display("TIME mul 2 %0d", cycles);
            $finish;
        end
        // 一条接一条的三次乘法，给波形用
        fast(3'd0, 32'd6, 32'd7, 1'b0);
        fast(3'd1, 32'hFFFF_FFFE, 32'h4000_0000, 1'b1);
        fast(3'd0, 32'd1000, 32'd1000, 1'b1);
        slow(1, 3'd5, 32'd1000, 32'd7, 0);
`ifndef NOWAVE
        $dumpoff;                                               // 波形只留开头这一段，后面几万次不记
`endif
        for (int k = 0; k < 8; k++)
            for (int i = 0; i < 8; i++)
                for (int j = 0; j < 8; j++) begin
                    slow(0, 3'(k), CORNER[i], CORNER[j], 0);
                    if (k >= 4) slow(1, 3'(k), CORNER[i], CORNER[j], 0);
                end
        for (int i = 0; i < 3000; i++) begin
            slow($urandom % 2, {1'b1, 2'($urandom)}, pick(), pick(), ($urandom % 8 == 0) ? 1 + $urandom % 34 : 0);
            slow(0, {1'b0, 2'($urandom)}, pick(), pick(), ($urandom % 8 == 0) ? 1 + $urandom % 34 : 0);
        end
        fast(3'd0, 32'd0, 32'd0, 1'b0);
        for (int i = 0; i < 20000; i++) fast({1'b0, 2'($urandom)}, pick(), pick(), 1'b1);
        $display("PASS  muldiv：%0d 次运算全部正确，另有 %0d 次中途被 flush", n_done, n_kill);
        $finish;
    end
endmodule
