// prienc 的测试台：N = 1、5、8 穷举，N = 32 试每一位单独为 1 再加随机数
`timescale 1ns/1ps
module tb_prienc;
    logic [0:0]  r1;
    logic [4:0]  r5;
    logic [7:0]  r8;
    logic [31:0] r32;
    logic        v1, v5, v8, v32;
    logic [0:0]  i1;                // N = 1 时编号也留 1 位，恒为 0
    logic [2:0]  i5, i8;
    logic [4:0]  i32;
    int          bad1 = 0, bad5 = 0, bad8 = 0, bad32 = 0;

    prienc #(.N(1))  d1  (.req(r1),  .idx(i1),  .valid(v1));
    prienc #(.N(5))  d5  (.req(r5),  .idx(i5),  .valid(v5));
    prienc #(.N(8))  d8  (.req(r8),  .idx(i8),  .valid(v8));
    prienc #(.N(32)) d32 (.req(r32), .idx(i32), .valid(v32));

    function automatic int top1(input logic [31:0] r);      // 最高的 1 在哪一位；没有就是 0
        for (int i = 31; i >= 0; i--)
            if (r[i]) return i;
        return 0;
    endfunction

    // 高位多出来的 x 或者接错宽度，都会让 !== 抓住
    task automatic check(input logic [31:0] v);
        r1 = v[0:0]; r5 = v[4:0]; r8 = v[7:0]; r32 = v;
        #1;
        if (v1  !== |r1  || i1  !== 1'b0)              bad1++;
        if (v5  !== |r5  || i5  !== 3'(top1(32'(r5)))) bad5++;
        if (v8  !== |r8  || i8  !== 3'(top1(32'(r8)))) bad8++;
        if (v32 !== |r32 || i32 !== 5'(top1(r32)))     bad32++;
    endtask

    initial begin
        // 编号的位宽也是要求的一部分：N = 1、5、8、32 时应当是 1、3、3、5 位
        if ($bits(d1.idx) != 1 || $bits(d5.idx) != 3 || $bits(d8.idx) != 3 || $bits(d32.idx) != 5) begin
            $display("  idx 的位宽是 %0d、%0d、%0d、%0d，应当是 1、3、3、5",
                     $bits(d1.idx), $bits(d5.idx), $bits(d8.idx), $bits(d32.idx));
            $display("FAIL  prienc：idx 的位宽不对");
            $fatal(1);
        end
        for (int i = 0; i < 256; i++) check(i);
        for (int i = 0; i < 32; i++) check(32'd1 << i);
        repeat (2000) check($urandom >> $urandom_range(0, 31));
        if (bad1 + bad5 + bad8 + bad32 != 0) begin
            $display("  不对的次数：N=1 有 %0d，N=5 有 %0d，N=8 有 %0d，N=32 有 %0d", bad1, bad5, bad8, bad32);
            $display("FAIL  prienc：不是每种宽度都对");
            $fatal(1);
        end
        $display("PASS  prienc：N = 1、5、8、32 都对");
        $finish;
    end
endmodule
