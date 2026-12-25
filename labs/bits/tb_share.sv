// share 的测试台：8 种输入全试。三态门的写法和选择器的写法在仿真里都能通过，区别要到综合时才看得见
`timescale 1ns/1ps
module tb_share;
    logic a, b, sel, y;
    int   bad = 0;

    share dut (.a(a), .b(b), .sel(sel), .y(y));

    initial begin
        for (int i = 0; i < 8; i++) begin
            {sel, a, b} = 3'(i);
            #1;
            if (y !== ((sel === 1'b1) ? b : a)) begin
                $display("  sel = %b，a = %b，b = %b：y = %b", sel, a, b, y);
                bad++;
            end
        end
        if (bad != 0) begin
            $display("FAIL  share：8 种输入里有 %0d 种不对", bad);
            $fatal(1);
        end
        $display("PASS  share：8 种输入都对");
        $finish;
    end
endmodule
