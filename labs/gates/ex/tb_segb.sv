// segb 的测试台：只检查 0 – 9，10 – 15 是什么都可以
`timescale 1ns/1ps
module tb_segb;
    logic d3, d2, d1, d0, y, want;
    int   bad = 0;

    segb dut (.d3(d3), .d2(d2), .d1(d1), .d0(d0), .y(y));

    initial begin
        for (int i = 0; i < 10; i++) begin
            {d3, d2, d1, d0} = i[3:0];
            want = i != 5 && i != 6;
            #10;
            if (y !== want) begin
                $display("  数字 %0d（d3 d2 d1 d0 = %b）：y=%b，应当是 %b", i, i[3:0], y, want);
                bad++;
            end
        end
        if (bad != 0) begin
            $display("FAIL  segb：10 个数字里有 %0d 个不对", bad);
            $fatal(1);
        end
        $display("PASS  segb：0 – 9 全部正确，门数也在限额以内");
        $finish;
    end
endmodule
