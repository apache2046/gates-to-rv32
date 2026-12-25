`timescale 1ns/1ps
module tb_fulladd2ha;
    logic a, b, cin, sum, cout;
    int   errors = 0;

    fulladd2ha dut (.*);

    initial begin
        for (int i = 0; i < 8; i++) begin
            {a, b, cin} = i[2:0]; #1;
            if (int'({cout, sum}) !== $countones({a, b, cin})) begin
                $display("  %b + %b + %b 得到 cout=%b sum=%b，应当是 %02b", a, b, cin, cout, sum, 2'($countones({a, b, cin})));
                errors++;
            end
        end
        if (errors != 0) $fatal(1, "FAIL  fulladd2ha：8 种输入里有 %0d 种不对", errors);
        $display("PASS  fulladd2ha：8 种输入全部正确");
        $finish;
    end
endmodule
