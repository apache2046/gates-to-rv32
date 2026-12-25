// 测试机。它不知道芯片里是什么电路，只会照着文件做四件事：移入、走一个周期、移出、比较。
// 文件每行一组向量：移入 _ 输入引脚 _ 输出引脚应当是 _ 移出来应当是（由 py/atpg.py --scan 生成）
`timescale 1ns/1ps
`ifndef CHAIN
 `define CHAIN 8
`endif
`ifndef COUNT
 `define COUNT 1
`endif
module tb_scan;
    localparam int L = `CHAIN;                  // 链上有几个触发器
    localparam int P = `COUNT;                  // 有几组向量

    logic clk = 1'b0, rst = 1'b0, kick = 1'b0, bark;
    logic scan_en = 1'b1, scan_in = 1'b0, scan_out;
    wdt dut (.clk(clk), .rst(rst), .kick(kick), .bark(bark),
             .scan_en(scan_en), .scan_in(scan_in), .scan_out(scan_out));

    typedef struct packed {
        logic [L-1:0] load;                     // 最高位最先移进去，它会走到链的尽头
        logic         rst, kick;
        logic         bark;
        logic [L-1:0] unload;                   // 最高位最先移出来
    } vector_t;
    vector_t pat [P];

    int    bad = 0;
    string file;
    always #5 clk = ~clk;

    task automatic check(input logic got, input logic want, input int k, input string what);
        if (got !== want) begin
            bad = bad + 1;
            if (bad <= 3) $display("      第 %0d 组：%s 应当是 %b，实际是 %b", k + 1, what, want, got);
        end
    endtask

    // 移 L 个周期：把 in 送进去，同时把上一组的结果 want 接出来核对（k < 0 表示还没有上一组）
    task automatic shift(input logic [L-1:0] in, input logic [L-1:0] want, input int k);
        for (int i = L - 1; i >= 0; i--) begin
            @(negedge clk);
            scan_en = 1'b1; scan_in = in[i];
            #4 if (k >= 0) check(scan_out, want[i], k, $sformatf("链上第 %0d 个触发器", i));
        end
    endtask

    initial begin
        if (!$value$plusargs("pat=%s", file)) file = "build/wdt8.scan";
        $readmemb(file, pat);
        if (!$test$plusargs("nodump")) begin
            $dumpfile("build/scan.vcd");
            $dumpvars(0, tb_scan);
        end
        for (int k = 0; k < P; k++) begin
            shift(pat[k].load, k > 0 ? pat[k-1].unload : '0, k - 1);
            @(negedge clk);                     // 关掉 scan_en，加上输入引脚，让电路正常地走一个周期
            scan_en = 1'b0; rst = pat[k].rst; kick = pat[k].kick;
            #4 check(bark, pat[k].bark, k, "输出引脚 bark");
        end
        shift('0, pat[P-1].unload, P - 1);
        if (bad == 0) $display("PASS  这颗芯片通过了全部 %0d 组向量，用了 %0d 个周期", P, P * (L + 1) + L);
        else begin
            $display("FAIL  这颗芯片有缺陷：%0d 处和应有的结果不符", bad);
            $fatal(1, "挑出一颗坏的");
        end
        $finish;
    end
endmodule
