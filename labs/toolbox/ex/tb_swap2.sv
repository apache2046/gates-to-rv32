// swap2 的测试台：8 种输入全部试一遍
`timescale 1ns/1ps
module tb_swap2;
    logic a, b, swap, x0, x1;
    int   bad = 0;

    swap2 dut (.a(a), .b(b), .swap(swap), .x0(x0), .x1(x1));

    initial begin
        for (int i = 0; i < 8; i++) begin
            {swap, a, b} = i[2:0];
            #10;
            if ({x0, x1} !== (swap ? {b, a} : {a, b})) begin
                $display("  swap=%b a=%b b=%b：x0=%b x1=%b，应当是 x0=%b x1=%b", swap, a, b, x0, x1, swap ? b : a, swap ? a : b);
                bad++;
            end
        end
        if (bad != 0) begin
            $display("FAIL  swap2：8 种输入里有 %0d 种不对", bad);
            $fatal(1);
        end
        $display("PASS  swap2：8 种输入全部正确");
        $finish;
    end
endmodule
