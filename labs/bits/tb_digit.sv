// digit 的测试台
`timescale 1ns/1ps
module tb_digit;
    logic [15:0] word;
    logic [1:0]  i;
    logic [3:0]  y;
    int          bad = 0;

    digit dut (.word(word), .i(i), .y(y));

    initial begin
        for (int n = 0; n < 200; n++) begin
            word = (n == 0) ? 16'hC0DE : 16'($urandom);
            for (int k = 0; k < 4; k++) begin
                i = 2'(k);
                #1;
                if (n == 0) $display("  word = %h，i = %0d：y = %h", word, i, y);
                if (y !== 4'(word >> (4 * k))) bad++;
            end
        end
        if (bad != 0) begin
            $display("FAIL  digit：800 次里有 %0d 次不对", bad);
            $fatal(1);
        end
        $display("PASS  digit：800 次都对");
        $finish;
    end
endmodule
