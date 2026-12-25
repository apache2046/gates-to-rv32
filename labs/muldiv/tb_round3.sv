`timescale 1ns/1ps
// round3 的测试台：丢 1、2、4、8 位，每种把 0 – 65535 全部试一遍。
//   逐个核对：误差不超过半格（截断是一格）；正好一半的时候，half_even 留下的是偶数
//   顺便求平均误差：一格是舍入以后最低位代表的大小
module round_check #(parameter int D = 4);
    logic [15:0]   x;
    logic [16-D:0] t, u, e;
    real           st = 0.0, su = 0.0, se = 0.0;
    int            bad = 0;

    round3 #(.W(16), .D(D)) dut (.x(x), .trunc(t), .half_up(u), .half_even(e));

    task automatic run;
        real exact, dt, du, de;
        for (int i = 0; i < 65536; i++) begin
            x = i[15:0];
            #1;
            exact = $itor(i) / $itor(1 << D);
            dt = $itor(t) - exact;
            du = $itor(u) - exact;
            de = $itor(e) - exact;
            if (dt > 0.0 || dt <= -1.0)                       bad++;
            if (du > 0.5 || du <= -0.5)                       bad++;
            if (de > 0.5 || de < -0.5)                        bad++;
            if ((de == 0.5 || de == -0.5) && e[0] !== 1'b0)   bad++;
            st += dt; su += du; se += de;
        end
        $display("  丢 %0d 位   %8.4f   %8.4f   %8.4f", D, st / 65536.0, su / 65536.0, se / 65536.0);
    endtask
endmodule

module tb_round3;
    round_check #(.D(1)) d1 ();
    round_check #(.D(2)) d2 ();
    round_check #(.D(4)) d4 ();
    round_check #(.D(8)) d8 ();
    int bad;

    initial begin
        $display("  平均误差，单位是一格");
        $display("                截断   四舍五入   向偶舍入");
        d1.run();
        d2.run();
        d4.run();
        d8.run();
        bad = d1.bad + d2.bad + d4.bad + d8.bad;
        if (bad != 0) begin
            $display("FAIL  round3：错了 %0d 处", bad);
            $fatal(1);
        end
        $display("PASS  round3：四种位数各 65536 个输入，全部正确");
        $finish;
    end
endmodule
