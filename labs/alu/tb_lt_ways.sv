// lt_ways 的测试台：8 位，65536 对输入全部试一遍，四种写法各记各的账
`timescale 1ns/1ps
module tb_lt_ways;
    logic [7:0] a, b;
    logic       by_case, by_flags, by_extend, by_flip, want;
    int         bad [4] = '{0, 0, 0, 0};

    lt_ways #(.N(8)) dut (.a(a), .b(b), .by_case(by_case), .by_flags(by_flags),
                          .by_extend(by_extend), .by_flip(by_flip));

    initial begin
        for (int i = 0; i < 65536; i++) begin
            {a, b} = i[15:0];
            #1;
            want = $signed(a) < $signed(b);
            if (by_case   !== want) bad[0]++;
            if (by_flags  !== want) bad[1]++;
            if (by_extend !== want) bad[2]++;
            if (by_flip   !== want) bad[3]++;
        end
        if (bad[0] + bad[1] + bad[2] + bad[3] != 0) begin
            $display("FAIL  lt_ways：四种写法各错 %0d、%0d、%0d、%0d 对", bad[0], bad[1], bad[2], bad[3]);
            $fatal(1);
        end
        $display("PASS  lt_ways：四种写法在 65536 对输入上都正确");
        $finish;
    end
endmodule
