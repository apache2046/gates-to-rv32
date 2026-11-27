// 8 位除法器：除数不为 0 的 65280 组全部检查。不另算一遍商，只验“商 × 除数 + 余数 = 被除数，且余数 < 除数”。
`timescale 1ns/1ps
module tb_div;
    localparam int N = 8;

    logic [N-1:0] a, b, q, r;

    div #(.N(N)) dut (.*);

    int errors = 0;
    initial begin
        for (int i = 0; i < 256; i++) begin
            for (int j = 1; j < 256; j++) begin
                a = i[N-1:0];
                b = j[N-1:0];
                #1;
                if (16'(q) * 16'(b) + 16'(r) !== 16'(a) || r >= b) begin
                    if (errors < 4) $display("FAIL  %0d ÷ %0d = %0d 余 %0d", a, b, q, r);
                    errors++;
                end
            end
        end
        a = 8'd200; b = 8'd7; #1;
        $display("%0d ÷ %0d = %0d 余 %0d", a, b, q, r);
        a = 8'd200; b = 8'd0; #1;
        $display("%0d ÷ %0d = %b 余 %b（仿真器说：不知道）", a, b, q, r);
        if (errors != 0) $fatal(1, "tb_div：%0d 组不对", errors);
        $display("PASS  div：65280 组都满足 商 × 除数 + 余数 = 被除数");
        $finish;
    end
endmodule
