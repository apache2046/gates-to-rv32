`timescale 1ns/1ps
// 展开器的穷举：65536 种编码一种一种送进去，结果写进 build/rvc.out，由 rvctable.py judge 去核对。
module tb_rvc;
    logic [15:0] c = 16'd0;
    logic [31:0] insn;
    logic        bad;
    rvc dut (.c, .insn, .bad);

    int f;
    initial begin
        f = $fopen("build/rvc.out", "w");
        for (int i = 0; i < 65536; i++) begin
            c = 16'(i);
            #1;
            $fwrite(f, "%b %h\n", bad, insn);
        end
        $fclose(f);
        $finish;
    end
endmodule
