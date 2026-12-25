// nibbles 的测试台：256 个输入全试，期望值用算术算出来，不用切片
`timescale 1ns/1ps
module tb_nibbles;
    logic [7:0]  d;
    logic [3:0]  hi;
    logic [7:0]  swapped;
    logic [15:0] twice;
    logic        msb;
    int          bad = 0;

    nibbles dut (.d(d), .hi(hi), .swapped(swapped), .twice(twice), .msb(msb));

    initial begin
        for (int i = 0; i < 256; i++) begin
            d = 8'(i);
            #1;
            if (i == 'hA5) $display("d = %h：hi = %h，swapped = %h，twice = %h，msb = %b", d, hi, swapped, twice, msb);
            if (hi !== 4'(i / 16) || swapped !== 8'((i % 16) * 16 + i / 16) || twice !== 16'(i * 257) || msb !== (i >= 128)) begin
                if (bad < 3) $display("  d = %h：hi = %h，swapped = %h，twice = %h，msb = %b", d, hi, swapped, twice, msb);
                bad++;
            end
        end
        if (bad != 0) begin
            $display("FAIL  nibbles：256 个输入里有 %0d 个不对", bad);
            $fatal(1);
        end
        $display("PASS  nibbles：256 个输入都对");
        $finish;
    end
endmodule
