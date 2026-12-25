// det1011 的测试台：两种规矩各例化一份，喂同样的位
`timescale 1ns/1ps
module tb_det1011;
    logic clk = 1'b0;
    logic rst, din, hit_ov, hit_no;

    det1011 #(.OVERLAP(1'b1)) dut_ov (.clk, .rst, .din, .hit(hit_ov));
    det1011 #(.OVERLAP(1'b0)) dut_no (.clk, .rst, .din, .hit(hit_no));

    always #5 clk = ~clk;

    // 参考模型：记住最近四位，以及其中有几位还没用过
    logic [3:0] last4 = 4'b0000;
    int         fresh = 0, n_ov = 0, n_no = 0, bad = 0;
    logic       want_ov, want_no;

    task automatic feed(input logic b);
        @(negedge clk) din = b;
        @(posedge clk); #1;
        last4 = {last4[2:0], b};
        fresh++;
        want_ov = (last4 == 4'b1011);
        want_no = (last4 == 4'b1011) && (fresh >= 4);
        if (want_no) fresh = 0;
        if (hit_ov !== want_ov || hit_no !== want_no) begin
            if (bad < 4) $display("  %0t ns：最近四位 %b，重叠版 hit=%b（应当 %b），不重叠版 hit=%b（应当 %b）",
                                  $time, last4, hit_ov, want_ov, hit_no, want_no);
            bad++;
        end
        if (hit_ov) n_ov++;
        if (hit_no) n_no++;
    endtask

    initial begin
        $timeformat(-9, 0, "", 0);
        $dumpfile("build/det1011.vcd");
        $dumpvars(0, tb_det1011);
        rst = 1'b1; din = 1'b0;
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        feed(1); feed(0); feed(1); feed(1); feed(0); feed(1); feed(1);
        $display("输入 1011011：重叠版命中 %0d 次，不重叠版命中 %0d 次", n_ov, n_no);
        repeat (4000) feed(1'($urandom));
        if (bad != 0) begin
            $display("FAIL  det1011：4007 位里有 %0d 位不对", bad);
            $fatal(1);
        end
        $display("PASS  det1011：4007 位输入，重叠版命中 %0d 次，不重叠版 %0d 次", n_ov, n_no);
        $finish;
    end
endmodule
