`timescale 1ns/1ps
// 三个输入只有 8 种，全部试一遍。标准答案是数一数输入里有几个 1，不用加号
module tb_fulladd;
    logic a, b, cin, sum, cout;
    int   errors = 0;

    fulladd dut (.*);

    initial begin
        $display("  a b cin | cout sum | 1 的个数");
        for (int i = 0; i < 8; i++) begin
            {a, b, cin} = i[2:0]; #1;
            if (int'({cout, sum}) === $countones({a, b, cin}))
                $display("  %b %b  %b  |  %b    %b  |  %0d", a, b, cin, cout, sum, $countones({a, b, cin}));
            else begin
                $display("  %b %b  %b  |  %b    %b  |  %0d   ✗", a, b, cin, cout, sum, $countones({a, b, cin}));
                errors++;
            end
        end
        if (errors != 0) $fatal(1, "FAIL  fulladd：8 种输入里有 %0d 种不对", errors);
        $display("PASS  fulladd：8 种输入全部正确");
        $finish;
    end
endmodule
