`timescale 1ns/1ps
// c2f 的测试台：4096 种读数全部试一遍，和实数算出来的华氏度比，记下最大误差。
// 常数 1.8 分别留 4、6、8、10、12、14 位小数
module c2f_check #(parameter int F = 8);
    logic signed [11:0] c;
    logic signed [13:0] y;
    real                worst = 0.0, at = 0.0;

    c2f #(.F(F)) dut (.c(c), .y(y));

    task automatic run;
        real want, err;
        for (int i = -2048; i < 2048; i++) begin
            c = i[11:0];
            #1;
            want = $itor(i) / 16.0 * 1.8 + 32.0;
            err  = $itor(y) / 16.0 - want;
            if (err < 0.0) err = -err;
            if (err > worst) begin worst = err; at = $itor(i) / 16.0; end
        end
        $display("  %2d 位小数：1.8 存成 %5d / %5d = %8.6f，最大误差 %7.4f 华氏度（在 %7.2f 摄氏度）",
                 F, dut.K, 2**F, $itor(dut.K) / $itor(2**F), worst, at);
    endtask
endmodule

module tb_c2f;
    c2f_check #(.F(4))  f4 ();
    c2f_check #(.F(6))  f6 ();
    c2f_check #(.F(8))  f8 ();
    c2f_check #(.F(10)) f10 ();
    c2f_check #(.F(12)) f12 ();
    c2f_check #(.F(14)) f14 ();

    initial begin
        f4.run();
        f6.run();
        f8.run();
        f10.run();
        f12.run();
        f14.run();
        // 输出一格是 1/16 度，再准也免不了半格的误差：0.03125。12 位小数应当只比它多一点点
        if (f12.worst > 0.04 || f14.worst > 0.034) begin
            $display("FAIL  c2f：误差比预计的大");
            $fatal(1);
        end
        $display("PASS  c2f：六种精度各 4096 个读数");
        $finish;
    end
endmodule
