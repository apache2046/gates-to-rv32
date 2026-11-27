`timescale 1ns/1ps
module tb_ksa;
    logic [7:0]  a, b, sum;
    logic        cin, cout;
    logic [31:0] a32, b32, sum32;
    logic        cin32, cout32;
    int          errors = 0;

    ksa #(.N(8))  dut8  (.*);
    ksa #(.N(32)) dut32 (.a(a32), .b(b32), .cin(cin32), .sum(sum32), .cout(cout32));

    initial begin
        for (int i = 0; i < (1 << 17); i++) begin           // 8 位：穷举
            {cin, a, b} = i[16:0]; #1;
            if ({cout, sum} !== 9'(a + b + cin)) errors++;
        end
        repeat (2000) begin                                 // 32 位：随机
            a32 = $urandom; b32 = $urandom; cin32 = 1'($urandom); #1;
            if ({cout32, sum32} !== 33'(a32 + b32 + cin32)) errors++;
        end
        if (errors != 0) $fatal(1, "ksa：%0d 组不对", errors);
        $display("PASS  ksa：8 位穷举 + 32 位随机 2000 组");
        $finish;
    end
endmodule
