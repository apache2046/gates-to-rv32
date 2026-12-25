// 练习 marchx 的测试台：四类毛病放遍所有位置、四种上电内容，再数一数每个格子读写了几次
`timescale 1ns/1ps
module tb_marchx;
    localparam int AW = 3, N = 1 << AW;
    logic clk = 1'b0, rst = 1'b1, start = 1'b0, done, fail, we, re, wdata, rdata, power_up = 1'b0;
    logic [1:0]    fill = 2'd0;
    logic [AW-1:0] addr, victim = '0, aggr = '0;
    logic [4:0]    kind = 5'd0;
    int            ops, spent;

    march   #(.AW(AW)) dut (.clk(clk), .rst(rst), .start(start), .algo(2'd3),
                            .done(done), .fail(fail),
                            .we(we), .re(re), .addr(addr), .wdata(wdata), .rdata(rdata));
    ram_bad #(.AW(AW)) mem (.clk(clk), .we(we), .re(re), .addr(addr), .wdata(wdata), .rdata(rdata),
                            .kind(kind), .victim(victim), .aggr(aggr),
                            .power_up(power_up), .fill(fill));
    always #5 clk = ~clk;
    always @(posedge clk) if (we || re) ops = ops + 1;

    task automatic run(input int k, input int v, input int g,
                       output logic always_bad, output logic ever_bad);
        always_bad = 1'b1;
        ever_bad   = 1'b0;
        for (int s = 0; s < 4; s++) begin
            @(negedge clk);
            kind = 5'(k); victim = AW'(v); aggr = AW'(g); fill = 2'(s); power_up = 1'b1;
            @(negedge clk) power_up = 1'b0; start = 1'b1; ops = 0;
            @(negedge clk) start = 1'b0;
            for (int t = 0; t < 400 && !done; t++) @(negedge clk);
            if (!done) begin
                $display("FAIL  marchx：表没有结尾，最后一行要写 LAST");
                $fatal(1, "停不下来");
            end
            always_bad = always_bad && fail;
            ever_bad   = ever_bad || fail;
        end
    endtask

    function automatic int class_of(input int k);
        case (k)
            1, 2:    return 0;
            3, 4:    return 1;
            13, 14:  return 2;
            5, 6:    return 3;
            default: return -1;
        endcase
    endfunction

    int   got [4], total [4], c, missed = 0;
    logic caught, ever;

    task automatic report(input string name, input int i);
        $display("      %s 抓住 %0d / %0d", name, got[i], total[i]);
        missed = missed + total[i] - got[i];
    endtask

    initial begin
        for (int i = 0; i < 4; i++) begin got[i] = 0; total[i] = 0; end
        repeat (2) @(negedge clk);
        rst = 1'b0;
        run(0, 0, 0, caught, ever);
        spent = ops / N;
        if (ever) begin
            $display("FAIL  marchx：把好的存储器判成了坏的（表里应当读到的值写错了？）");
            $fatal(1, "误杀");
        end
        for (int k = 1; k <= 14; k++) begin
            c = class_of(k);
            if (c >= 0)
                for (int v = 0; v < N; v++)
                    for (int g = 0; g < N; g++) begin
                        if (c <= 1 ? g != 0 : g == v) continue;
                        total[c] = total[c] + 1;
                        run(k, v, g, caught, ever);
                        if (caught) got[c] = got[c] + 1;
                    end
        end
        $display("      每个格子读写 %0d 次", spent);
        report("固定为 0 或 1      ：", 0);
        report("升不上去或降不下来 ：", 1);
        report("地址译码器错       ：", 2);
        report("邻居翻转，它取反   ：", 3);
        if (missed != 0) begin
            $display("FAIL  marchx：还漏掉 %0d 种", missed);
            $fatal(1, "漏网");
        end
        if (spent > 6) begin
            $display("FAIL  marchx：都抓住了，但每个格子用了 %0d 次，只许 6 次", spent);
            $fatal(1, "太慢");
        end
        $display("PASS  marchx：6 次以内，四类毛病全部抓住");
        $finish;
    end
endmodule
