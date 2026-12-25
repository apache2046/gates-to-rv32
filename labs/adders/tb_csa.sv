`timescale 1ns/1ps
// 三个 4 位数一共 4096 种组合，全部试一遍：两个输出换算成数，加起来要等于原来三个数的和
module tb_csa;
    logic [3:0] x, y, z, s, c;
    int         errors = 0;

    csa #(.N(4)) dut (.*);

    initial begin
        x = 4'd13; y = 4'd7; z = 4'd11; #1;
        $display("  %b + %b + %b：s=%b c=%b，%0d + 2 × %0d = %0d", x, y, z, s, c, s, c, int'(s) + 2 * int'(c));
        for (int i = 0; i < 4096; i++) begin
            {x, y, z} = i[11:0]; #1;
            if (int'(s) + 2 * int'(c) !== int'(x) + int'(y) + int'(z)) errors++;
        end
        if (errors != 0) $fatal(1, "FAIL  csa：4096 组里有 %0d 组不对", errors);
        $display("PASS  csa：4096 组，s + 2c 总是等于 x + y + z");
        $finish;
    end
endmodule
