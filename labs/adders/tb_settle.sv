`timescale 1ns/1ps
// 量一量要等多久。先让输入全是 x，等电路里全变成 x；再加上真正的输入，看过几纳秒所有输出才确定下来。
// 每个单元的延迟都是 1 ns，所以等了几纳秒，就是穿过了几级。
//   -DADDER=模块名  -DW=位宽  -DFIX（模块没有参数 N 时加上）
`ifndef ADDER
`define ADDER ripple
`endif
`ifndef W
`define W 32
`endif
module tb_settle;
    localparam int N = `W;
    logic [N-1:0] a, b, sum;
    logic         cin, cout;
`ifdef FIX
    `ADDER dut (.*);
`else
    `ADDER #(.N(N)) dut (.*);
`endif

    int     t, worst = 0, tried = 0, most = 0;
    int     hist [0:511];
    longint total = 0;
    logic [N-1:0] wa, wb, ta, tb;
    logic         wc;

    task automatic one(input logic [N-1:0] ia, input logic [N-1:0] ib, input logic ic);
        a = 'x; b = 'x; cin = 1'bx;
        #400;                                       // 等 x 传遍整个电路
        a = ia; b = ib; cin = ic;
        t = 0;
        #0.5;
        while ((^{cout, sum}) === 1'bx) begin
            #1; t++;
            if (t > 400) $fatal(1, "FAIL  400 ns 之后输出里还有 x");
        end
        tried++;
        if (t > worst) begin worst = t; wa = ia; wb = ib; wc = ic; end
    endtask

    function automatic logic [N-1:0] rnd();
        logic [127:0] r;
        r = {$urandom, $urandom, $urandom, $urandom};
        return r[N-1:0];
    endfunction

    initial begin
        foreach (hist[i]) hist[i] = 0;
        for (int i = 0; i < 10000; i++) begin       // 随机数：统计平均，画分布
            one(rnd(), rnd(), 1'($urandom));
            hist[t]++;
            total += t;
        end
        for (int lo = -1; lo < N; lo++) for (int hi = lo; hi < N; hi++) begin
            ta = rnd(); tb = rnd();                 // 进位从 lo 位出发（-1 表示从 cin 出发），传到 hi 位
            if (lo >= 0) begin ta[lo] = 1'b1; tb[lo] = 1'b1; end
            for (int i = lo + 1; i <= hi; i++) tb[i] = ~ta[i];
            one(ta, tb, 1'b1);
        end
        if ($test$plusargs("hist")) begin
            for (int i = 0; i < 512; i++) if (hist[i] != 0) begin $display("  %3d 级 %5d 组", i, hist[i]); most = i; end
            $display("随机数里最久的一次：%0d 级", most);
        end
        $display("平均 %0.2f 级，最久 %0d 级：%h + %h + %b（一共试了 %0d 组）", real'(total) / 10000.0, worst, wa, wb, wc, tried);
        $finish;
    end
endmodule
