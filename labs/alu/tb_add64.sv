// add64 的测试台：边界值和随机数，标准答案用 64 位的 +
`timescale 1ns/1ps
module tb_add64;
    logic [63:0] a, b, y;
    int          bad = 0, carries = 0, total = 0;

    add64 dut (.a(a), .b(b), .y(y));

    localparam logic [31:0] C [5] = '{32'h0000_0000, 32'h0000_0001, 32'h7FFF_FFFF,
                                      32'h8000_0000, 32'hFFFF_FFFF};

    task automatic check(input logic [63:0] x, input logic [63:0] z);
        a = x; b = z;
        #1;
        total++;
        carries += int'(dut.c[0]);
        if (y !== x + z) begin
            if (bad < 4) $display("  %h + %h：y=%h，应当是 %h", x, z, y, x + z);
            bad++;
        end
    endtask

    initial begin
        for (int i = 0; i < 625; i++) check({C[i / 125], C[i / 25 % 5]}, {C[i / 5 % 5], C[i % 5]});
        repeat (5000) check({$urandom, $urandom}, {$urandom, $urandom});
        if (bad != 0) begin
            $display("FAIL  add64：%0d 组里错了 %0d 组", total, bad);
            $fatal(1);
        end
        $display("PASS  add64：%0d 组全部正确，其中 %0d 组的低 32 位向高位进了 1", total, carries);
        $finish;
    end
endmodule
