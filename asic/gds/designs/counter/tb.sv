// 计数器的测试台：RTL 和布线后的门级网表用同一份。
//   +sdf=文件    门级仿真时读入 SDF（从版图提取的延迟）
//   +vcd=文件    写波形
`timescale 1ns/1ps
module tb;
    logic       clk = 1'b0;
    logic       rst = 1'b1;
    logic       en  = 1'b0;
    logic [7:0] q;
    logic [7:0] want = 8'd0;          // 参考模型：测试台自己算的正确答案
    int         errors = 0, checks = 0;
    string      vcd_file;

    counter dut (.clk, .rst, .en, .q);

`ifndef HALF
`define HALF 5
`endif
    always #`HALF clk = ~clk;

`ifdef SDF_FILE
    initial $sdf_annotate(`SDF_FILE, dut);
`endif

    initial if ($value$plusargs("vcd=%s", vcd_file)) begin
        $dumpfile(vcd_file);
        $dumpvars(0, tb);
    end

    // 输入在时钟的下降沿变，离上升沿半个周期，不会撞上建立、保持时间
    initial begin
        repeat (3) @(negedge clk);
        rst = 1'b0;
        for (int i = 0; i < 700; i++) begin
            en = (i % 7 != 3) && (i % 11 != 5);          // 大多数拍加 1，偶尔停一拍；700 拍里会回绕两次
            if (i == 400) rst = 1'b1;                    // 中途再复位一次
            if (i == 402) rst = 1'b0;
            @(posedge clk);
            if (rst)     want = 8'd0;
            else if (en) want = want + 8'd1;
            @(negedge clk);
            checks++;
            if (q !== want) begin
                errors++;
                if (errors <= 5) $display("第 %0d 拍：q = %h，应当是 %h", i, q, want);
            end
        end
        if (errors == 0) $display("PASS  counter：%0d 次比较全部正确", checks);
        else             $display("FAIL  counter：%0d 次比较里错了 %0d 次", checks, errors);
        $finish;
    end
endmodule
