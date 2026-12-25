// mux2_gates 的测试台：8 种输入全部试一遍
`timescale 1ns/1ps
module tb_mux2_gates;
    logic a, b, sel, y, want;
    int   bad = 0;

    mux2_gates dut (.a(a), .b(b), .sel(sel), .y(y));

    initial begin
        for (int i = 0; i < 8; i++) begin
            {sel, a, b} = i[2:0];
            want = sel ? b : a;
            #10;
            if (y !== want) begin
                $display("  sel=%b a=%b b=%b：y=%b，应当是 %b", sel, a, b, y, want);
                bad++;
            end
        end
        if (bad != 0) begin
            $display("FAIL  mux2_gates：8 种输入里有 %0d 种不对", bad);
            $fatal(1);
        end
        $display("PASS  mux2_gates：8 种输入全部正确");
        $finish;
    end
endmodule
