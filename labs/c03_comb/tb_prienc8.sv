`timescale 1ns/1ps
module tb_prienc8;
    logic [7:0] req;
    logic [2:0] idx;
    logic       valid;
    int         errors = 0;

    prienc8 dut (.*);

    // 参考答案换一种算法：从高到低找第一个 1
    function automatic logic [3:0] model(input logic [7:0] r);
        for (int i = 7; i >= 0; i--) if (r[i]) return {1'b1, i[2:0]};
        return 4'b0000;
    endfunction

    initial begin
        $dumpfile("build/prienc8.vcd");
        $dumpvars(0, tb_prienc8);
        for (int v = 0; v < 256; v++) begin          // 输入只有 256 种：全部试一遍
            req = v[7:0]; #10;
            if ({valid, idx} !== model(req)) begin
                if (errors < 4) $display("FAIL  req=%b  valid=%b idx=%0d", req, valid, idx);
                errors++;
            end
        end
        if (errors != 0) $fatal(1, "prienc8：%0d 种输入不对", errors);
        $display("PASS  prienc8：256 种输入全部正确");
        $finish;
    end
endmodule
