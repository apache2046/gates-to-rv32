// 8 位乘法器穷举 65536 组；参考模型不用 *，用“移位再相加”一位一位地算。
`timescale 1ns/1ps
module tb_mul;
    localparam int N = 8;

    logic [N-1:0]   a, b;
    logic [2*N-1:0] p;

    mul #(.N(N)) dut (.*);

    // 参考模型：b 的第 i 位是 1，就把 a 左移 i 位加进去
    function automatic logic [2*N-1:0] shift_add(input logic [N-1:0] x, input logic [N-1:0] y);
        shift_add = '0;
        for (int i = 0; i < N; i++)
            if (y[i]) shift_add = shift_add + ({{N{1'b0}}, x} << i);
    endfunction

    int errors = 0;
    initial begin
        for (int i = 0; i < 256; i++) begin
            for (int j = 0; j < 256; j++) begin
                a = i[N-1:0];
                b = j[N-1:0];
                #1;
                if (p !== shift_add(a, b)) begin
                    if (errors < 4) $display("FAIL  %0d × %0d = %0d，应为 %0d", a, b, p, shift_add(a, b));
                    errors++;
                end
            end
        end
        a = 8'd13; b = 8'd11; #1;
        $display("%0d × %0d = %0d（%b × %b = %b）", a, b, p, a, b, p);
        a = 8'd255; b = 8'd255; #1;
        $display("%0d × %0d = %0d：8 位乘 8 位，积要 16 位才装得下", a, b, p);
        // 同样的位，按有符号数读：低 8 位和无符号乘法一样，高 8 位不一样
        a = 8'hFD; b = 8'd5; #1;
        $display("0xFD × 5：无符号读是 %0d × 5 = %0d；有符号读是 %0d × 5 = %0d。两个积的低 8 位都是 %h",
                 a, p, $signed(a), $signed(a) * $signed({1'b0, b}), p[7:0]);
        if (errors != 0) $fatal(1, "tb_mul：%0d 组不对", errors);
        $display("PASS  mul：65536 组与“移位再相加”的结果完全一致");
        $finish;
    end
endmodule
