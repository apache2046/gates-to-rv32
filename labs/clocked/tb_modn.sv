// modn 的测试台（N = 5）：数到 4 之后回到 0；停在 4 不数的时候，carry 不许是 1
`timescale 1ns/1ps
module tb_modn;
    logic       clk = 1'b0;
    logic       rst, en, carry;
    logic [2:0] q;

    modn #(.N(5)) dut (.clk(clk), .rst(rst), .en(en), .q(q), .carry(carry));

    always #5 clk = ~clk;

    // 下降沿之后 1 ns 看 carry（它是组合逻辑，en 一变就跟着变），上升沿之后 1 ns 看 q
    task automatic step(input logic e, input logic want_c, input logic [2:0] want_q);
        en = e;
        #1;
        if (carry !== want_c) begin
            $display("FAIL  modn：%0t ns，q=%0d en=%b 时 carry=%b，应当是 %b", $time, q, en, carry, want_c);
            $fatal(1, "进位不对");
        end
        @(posedge clk); #1;
        if (q !== want_q) begin
            $display("FAIL  modn：%0t ns，q=%0d，应当是 %0d", $time, q, want_q);
            $fatal(1, "数得不对");
        end
        @(negedge clk);
    endtask

    initial begin
        $timeformat(-9, 0, "", 0);
        $dumpfile("build/modn.vcd");
        $dumpvars(0, tb_modn);
        rst = 1'b1; en = 1'b0;
        @(negedge clk); rst = 1'b0;
        //   en    carry 之后的 q
        step(1'b1, 1'b0, 3'd1);
        step(1'b1, 1'b0, 3'd2);
        step(1'b1, 1'b0, 3'd3);
        step(1'b1, 1'b0, 3'd4);
        step(1'b1, 1'b1, 3'd0);      // 4 → 0：这个周期有进位
        step(1'b1, 1'b0, 3'd1);
        step(1'b1, 1'b0, 3'd2);
        step(1'b1, 1'b0, 3'd3);
        step(1'b1, 1'b0, 3'd4);
        step(1'b0, 1'b0, 3'd4);      // 停在 4：没有在数，就不许进位
        step(1'b0, 1'b0, 3'd4);
        step(1'b1, 1'b1, 3'd0);      // 又开始数：这个周期才进位
        step(1'b1, 1'b0, 3'd1);
        $display("PASS  modn：五个数一圈，进位只在真的绕回去的那个周期");
        $finish;
    end
endmodule
