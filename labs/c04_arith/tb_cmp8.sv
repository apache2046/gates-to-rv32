`timescale 1ns/1ps
module tb_cmp8;
    logic [7:0] a, b;
    logic       eq, ltu, lt;
    int         errors = 0;

    cmp8 dut (.*);

    initial begin
        for (int i = 0; i < 65536; i++) begin
            {a, b} = i[15:0]; #1;
            if (eq !== (a == b) || ltu !== (a < b) || lt !== ($signed(a) < $signed(b))) begin
                if (errors < 4) $display("FAIL  a=%h (%0d) b=%h (%0d)  eq=%b ltu=%b lt=%b", a, $signed(a), b, $signed(b), eq, ltu, lt);
                errors++;
            end
        end
        if (errors != 0) $fatal(1, "cmp8：%0d 组不对", errors);
        $display("PASS  cmp8：65536 种输入全部正确");
        $finish;
    end
endmodule
