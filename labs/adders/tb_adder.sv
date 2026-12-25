`timescale 1ns/1ps
// 所有加法器共用的测试台，编译时用 -DADDER=模块名 选被测的是哪一个。
//   8 位：131072 种输入全部试一遍
//   32 位和 64 位：边界值；进位从每一位出发、走每一种距离；再加随机数
// 运行时加 +uniform，32 位和 64 位就只用随机数，看看会漏掉什么
// 模块的宽度写死、没有参数 N 时，再加一个 -DFIX=16 这样的定义
`ifndef ADDER
`define ADDER ripple
`endif
`define STR(x) `"x`"

module adder_check #(parameter int N = 8);
    logic [N-1:0] a, b, sum;
    logic         cin, cout;
    int           tried = 0, wrong = 0;

`ifdef FIX
    `ADDER dut (.*);
`else
    `ADDER #(.N(N)) dut (.*);
`endif

    // 标准答案用语言自带的 +，在 N + 1 位里算，进位不会丢
    task automatic one(input logic [N-1:0] ta, input logic [N-1:0] tb, input logic tc);
        logic [N:0] want;
        a = ta; b = tb; cin = tc;
        #1;
        want = {1'b0, ta} + {1'b0, tb} + {{N{1'b0}}, tc};
        tried++;
        if ({cout, sum} !== want) begin
            if (wrong < 2) $display("  %0d 位：%h + %h + %b 得到 %h，应当是 %h", N, a, b, cin, {cout, sum}, want);
            wrong++;
        end
    endtask

    function automatic logic [N-1:0] rnd();
        logic [63:0] r;
        r = {$urandom, $urandom};
        return r[N-1:0];
    endfunction

    task automatic run(input bit uniform);
        logic [N-1:0] v [7];
        logic [N-1:0] ta, tb;
        if (N <= 8) begin
            for (int i = 0; i < 2 ** (2*N+1); i++) one(i[N-1:0], i[2*N-1:N], i[2*N]);
            return;
        end
        if (!uniform) begin
            // 边界值两两组合
            v[0] = '0;             v[1] = {{(N-1){1'b0}}, 1'b1};   v[2] = '1;   v[3] = {1'b1, {(N-1){1'b0}}};
            v[4] = {1'b0, {(N-1){1'b1}}};   v[5] = {(N/2){2'b01}};   v[6] = {(N/2){2'b10}};
            foreach (v[i]) foreach (v[j]) begin one(v[i], v[j], 1'b0); one(v[i], v[j], 1'b1); end
            // 进位在 lo 位产生，一路传到 hi 位；别的位随机
            for (int lo = 0; lo < N; lo++) for (int hi = lo; hi < N; hi++) begin
                ta = rnd(); tb = rnd();
                ta[lo] = 1'b1; tb[lo] = 1'b1;
                for (int i = lo + 1; i <= hi; i++) tb[i] = ~ta[i];
                one(ta, tb, 1'b0);
            end
        end
        for (int i = 0; i < 5000; i++) one(rnd(), rnd(), 1'($urandom));
    endtask
endmodule

module tb_adder;
    bit uniform;
`ifdef FIX
    adder_check #(.N(`FIX)) w ();
    initial begin
        uniform = $test$plusargs("uniform");
        w.run(uniform);
        if (w.wrong != 0) $fatal(1, "FAIL  %s：%0d 组里有 %0d 组不对", `STR(`ADDER), w.tried, w.wrong);
        $display("PASS  %s：%0d 位 %0d 组，全部正确", `STR(`ADDER), `FIX, w.tried);
        $finish;
    end
`else
    adder_check #(.N(8))  w8 ();
    adder_check #(.N(32)) w32 ();
    adder_check #(.N(64)) w64 ();
    initial begin
        uniform = $test$plusargs("uniform");
        w8.run(uniform);
        w32.run(uniform);
        w64.run(uniform);
        if (w8.wrong + w32.wrong + w64.wrong != 0)
            $fatal(1, "FAIL  %s：8 位 %0d 组、32 位 %0d 组、64 位 %0d 组不对",
                   `STR(`ADDER), w8.wrong, w32.wrong, w64.wrong);
        $display("PASS  %s：8 位 %0d 组，32 位 %0d 组，64 位 %0d 组，全部正确",
                 `STR(`ADDER), w8.tried, w32.tried, w64.tried);
        $finish;
    end
`endif
endmodule
