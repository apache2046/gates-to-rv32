`timescale 1ns/1ps
module tb_ripple;
    logic [7:0] a, b, sum;
    logic       cin, cout;
    int         errors = 0;

    ripple #(.N(8)) dut (.*);

    initial begin
        $dumpfile("build/ripple.vcd");
        $dumpvars(0, tb_ripple);
        // 8 位加法器的输入一共 2^17 种，全部试一遍；参考答案用语言自带的 +
        for (int i = 0; i < (1 << 17); i++) begin
            {cin, a, b} = i[16:0]; #1;
            if ({cout, sum} !== 9'(a + b + cin)) begin
                if (errors < 4) $display("FAIL  %0d + %0d + %0d = %0d", a, b, cin, {cout, sum});
                errors++;
            end
        end
        if (errors != 0) $fatal(1, "ripple：%0d 组不对", errors);
        $display("PASS  ripple：131072 种输入全部正确");
        $finish;
    end
endmodule
