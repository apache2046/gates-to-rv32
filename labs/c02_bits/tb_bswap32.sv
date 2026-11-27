`timescale 1ns/1ps
module tb_bswap32;
    logic [31:0] d, y;
    int          errors = 0;

    bswap32 dut (.*);

    task automatic check(input logic [31:0] t);
        logic [31:0] want;
        d = t; #10;
        for (int i = 0; i < 4; i++) want[8*i +: 8] = t[8*(3-i) +: 8];   // 第 i 个字节来自第 3-i 个
        if (y !== want) begin
            if (errors < 4) $display("FAIL  d=%h  y=%h，期望 %h", t, y, want);
            errors++;
        end
    endtask

    initial begin
        check(32'h1122_3344);
        check(32'hdead_beef);
        check(32'h0000_00ff);
        for (int i = 0; i < 100; i++) check($urandom);
        if (errors != 0) $fatal(1, "bswap32：%0d 组不对", errors);
        $display("PASS  bswap32");
        $finish;
    end
endmodule
