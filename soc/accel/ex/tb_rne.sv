// 练习 rne 的测试台：用 64 位的整数算出标准答案。三分之一的题故意出成正好一半
`timescale 1ns/1ps
module tb_rne;
    logic [31:0] acc, out;
    logic [4:0]  shift;
    int          seed = 11, halves = 0;
    longint      v, unit, whole, rest, want;

    rne dut (.*);

    initial begin
        for (int t = 0; t < 20000; t++) begin
            shift = 5'(1 + $unsigned($random(seed)) % 31);
            acc   = $random(seed);
            if (t % 4 == 0) acc = 32'($signed(acc) >>> ($unsigned($random(seed)) % 32));       // 小一点的数也要有
            if (t % 3 == 0) acc = (acc >> shift << shift) | (32'd1 << (shift - 5'd1));          // 正好一半
            if (t < 4)      acc = t == 0 ? 32'h8000_0000 : t == 1 ? 32'h7fff_ffff : t == 2 ? 32'd0 : 32'hffff_ffff;
            v     = 64'($signed(acc));
            unit  = 64'd1 <<< shift;
            whole = v >>> shift;
            rest  = v - whole * unit;
            want  = 2 * rest > unit || (2 * rest == unit && whole % 2 != 0) ? whole + 1 : whole;
            halves += int'(2 * rest == unit);
            #1;
            if (out !== 32'(want))
                $fatal(1, "FAIL  rne：%0d ÷ 2^%0d = %0.3f，应当是 %0d，得到 %0d", v, shift, real'(v) / real'(unit), want, $signed(out));
        end
        $display("PASS  rne：20000 道题，其中 %0d 道正好一半", halves);
        $finish;
    end
endmodule
