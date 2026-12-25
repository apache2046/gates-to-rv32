// 四种测试算法 × 六类毛病：每一类把所有可能的位置都放一遍，数一数各抓住多少。
// 上电时存储器里是什么没人知道，所以每种毛病都从四种初始内容各测一遍，四遍都抓住才算抓住
`timescale 1ns/1ps
module tb_march;
    localparam int AW = 3, N = 1 << AW;

    logic clk = 1'b0, rst = 1'b1, start = 1'b0, done, fail, we, re, wdata, rdata, power_up = 1'b0;
    logic [1:0]    algo = 2'd0, fill = 2'd0;
    logic [AW-1:0] addr, victim = '0, aggr = '0;
    logic [4:0]    kind = 5'd0;

    march   #(.AW(AW)) dut (.clk(clk), .rst(rst), .start(start), .algo(algo),
                            .done(done), .fail(fail),
                            .we(we), .re(re), .addr(addr), .wdata(wdata), .rdata(rdata));
    ram_bad #(.AW(AW)) mem (.clk(clk), .we(we), .re(re), .addr(addr), .wdata(wdata), .rdata(rdata),
                            .kind(kind), .victim(victim), .aggr(aggr),
                            .power_up(power_up), .fill(fill));
    always #5 clk = ~clk;

    int ops;                                         // 这次一共做了多少次读写
    always @(posedge clk) if (we || re) ops = ops + 1;

    // 用算法 a 测一块带毛病 k 的存储器。always_bad：四种初始内容都抓住；ever_bad：至少有一次说它坏
    task automatic run(input int a, input int k, input int v, input int g,
                       output logic always_bad, output logic ever_bad);
        always_bad = 1'b1;
        ever_bad   = 1'b0;
        for (int s = 0; s < 4; s++) begin
            @(negedge clk);
            algo = 2'(a); kind = 5'(k); victim = AW'(v); aggr = AW'(g);
            fill = 2'(s); power_up = 1'b1;
            @(negedge clk) power_up = 1'b0; start = 1'b1; ops = 0;
            @(negedge clk) start = 1'b0;
            while (!done) @(negedge clk);
            always_bad = always_bad && fail;
            ever_bad   = ever_bad || fail;
        end
    endtask

    // ram_bad 的 kind 属于哪一类
    function automatic int class_of(input int k);
        case (k)
            1, 2:         return 0;                  // 固定为 0 / 1
            3, 4:         return 1;                  // 升不上去 / 降不下来
            13, 14:       return 2;                  // 译码器
            5, 6:         return 3;                  // 邻居翻转，它取反
            7, 8, 9, 10:  return 4;                  // 邻居翻转，它变成定值
            default:      return 5;                  // 邻居是某个值，就按住它
        endcase
    endfunction

    int   got [24], total [6], n_ops [4];            // got[类 * 4 + 算法]
    int   c, escaped = 0;
    logic caught, ever;

    task automatic report(input string name, input int i);
        $display("%s %4d 种  %6d  %6d  %6d  %8d", name, total[i],
                 got[4*i], got[4*i+1], got[4*i+2], got[4*i+3]);
        escaped = escaped + total[i] - got[4*i+3];
    endtask

    initial begin
        if ($test$plusargs("dump")) begin
            $dumpfile("build/march.vcd");
            $dumpvars(0, tb_march);
        end
        for (int i = 0; i < 24; i++) got[i] = 0;
        for (int i = 0; i < 6; i++) total[i] = 0;
        repeat (2) @(negedge clk);
        rst = 1'b0;

        for (int a = 0; a < 4; a++) begin            // 好的存储器必须放行，不管上电时里面是什么
            run(a, 0, 0, 0, caught, ever);
            n_ops[a] = ops;
            if (ever) begin
                $display("FAIL  march：算法 %0d 把好的存储器判成了坏的", a);
                $fatal(1, "误杀");
            end
        end

        for (int k = 1; k <= 16; k++) begin
            c = class_of(k);
            for (int v = 0; v < N; v++)
                for (int g = 0; g < N; g++) begin
                    if (c <= 1 ? g != 0 : g == v) continue;        // 前两类只和自己有关；其余的，邻居不能是自己
                    total[c] = total[c] + 1;
                    for (int a = 0; a < 4; a++) begin
                        run(a, k, v, g, caught, ever);
                        if (caught) got[4*c+a] = got[4*c+a] + 1;
                    end
                end
        end

        $display("                              全0全1  棋盘格   MATS+  March C-");
        $display("每个格子读写几次              %6d  %6d  %6d  %8d",
                 n_ops[0] / N, n_ops[1] / N, n_ops[2] / N, n_ops[3] / N);
        report("固定为 0 或 1       ", 0);
        report("升不上去或降不下来  ", 1);
        report("地址译码器错        ", 2);
        report("邻居翻转，它取反    ", 3);
        report("邻居翻转，它变成定值", 4);
        report("邻居是某值就按住它  ", 5);
        if (escaped != 0) begin
            $display("FAIL  march：March C- 漏掉了 %0d 种", escaped);
            $fatal(1, "漏网");
        end
        $display("PASS  march：好的存储器全部放行，March C- 一种毛病也没有漏掉");
        $finish;
    end
endmodule
