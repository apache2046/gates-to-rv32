// updown 的测试台：先走一段固定的过程（两头的边界都碰到），再随机走 2000 个周期。
// 应当是多少，由一个普通的整数 model 按同样的规则算出来，每个周期都比
`timescale 1ns/1ps
module tb_updown;
    logic       clk = 1'b0;
    logic       rst, load, en, up;
    logic [3:0] d, q;

    updown dut (.clk(clk), .rst(rst), .load(load), .d(d), .en(en), .up(up), .q(q));

    always #5 clk = ~clk;

    int model = 0;
    task automatic step(input logic r, input logic l, input logic [3:0] dv, input logic e, input logic u);
        rst = r; load = l; d = dv; en = e; up = u;
        @(posedge clk); #1;
        if (r)            model = 0;
        else if (l)       model = int'(dv);
        else if (e && u)  model = (model < 15) ? model + 1 : 15;
        else if (e && !u) model = (model > 0)  ? model - 1 : 0;
        if (int'(q) != model || $isunknown(q)) begin
            $display("FAIL  updown：%0t ns，rst=%b load=%b en=%b up=%b，q=%0d，应当是 %0d", $time, r, l, e, u, q, model);
            $fatal(1, "数得不对");
        end
        @(negedge clk);
    endtask

    initial begin
        $timeformat(-9, 0, "", 0);
        $dumpfile("build/updown.vcd");
        $dumpvars(0, tb_updown);
        step(1'b1, 1'b0, 4'd0, 1'b0, 1'b0);               // 复位
        step(1'b0, 1'b1, 4'd13, 1'b1, 1'b1);              // 装入 13；en 也是 1，但装入优先
        repeat (4) step(1'b0, 1'b0, 4'd0, 1'b1, 1'b1);    // 14、15、15、15：到顶就停
        repeat (2) step(1'b0, 1'b0, 4'd0, 1'b1, 1'b0);    // 14、13
        step(1'b0, 1'b1, 4'd1, 1'b0, 1'b0);               // 装入 1
        repeat (3) step(1'b0, 1'b0, 4'd0, 1'b1, 1'b0);    // 0、0、0：到底也停
        $dumpoff;
        repeat (2000) step($urandom % 40 == 0, $urandom % 12 == 0, 4'($urandom), $urandom % 4 != 0, $urandom % 3 != 0);
        $display("PASS  updown：固定的一段加随机的 2000 个周期都对");
        $finish;
    end
endmodule
