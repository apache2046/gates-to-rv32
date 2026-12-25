`timescale 1ns/1ps
// fp16 运算器的测试台：测试向量和标准答案都是 fpvec.py 算好的，从文件读进来逐位比。
// 编译时用 -DFP=模块名 选被测的是哪一个，运行时用 +vec=文件 指定向量
`ifndef FP
`define FP fp16mul
`endif
`define STR(x) `"x`"

module tb_fp16;
    logic [15:0] a, b, y, want;
    logic [47:0] line;
    string       path;
    int          file, total, bad = 0;

    `FP dut (.a(a), .b(b), .y(y));

    // 只用来打印：把 fp16 换成实数。规格化数的值 = 1.尾数 × 2 的（阶码 − 15）次方
    function automatic string show(input logic [15:0] h);
        real v;
        v = (1.0 + $itor(h[9:0]) / 1024.0) * (2.0 ** ($itor(h[14:10]) - 15.0));
        if (h[14:10] == 5'd0) v = 0.0;
        show = $sformatf("%g", v);
        if (h[14:10] == 5'd31) show = "inf";
        if (h[15]) show = {"-", show};
        if (h[14:10] == 5'd31 && h[9:0] != 0) show = "NaN";
    endfunction

    initial begin
        void'($value$plusargs("vec=%s", path));
        file = $fopen(path, "r");
        void'($fscanf(file, "%h", line));
        total = int'(line);
        for (int i = 0; i < total; i++) begin
            void'($fscanf(file, "%h", line));
            {a, b, want} = line;
            #1;
            if (y !== want) begin
                if (bad < 3) $display("  a=%h（%s） b=%h（%s）：y=%h（%s），应当是 %h（%s）",
                                      a, show(a), b, show(b), y, show(y), want, show(want));
                bad++;
            end
        end
        if (total < 1000) bad++;                    // 向量没有读进来，也算不通过
        if (bad != 0) begin
            $display("FAIL  %s：%0d 组里错了 %0d 组", `STR(`FP), total, bad);
            $fatal(1);
        end
        $display("PASS  %s：%0d 组和 Python 的结果逐位相同", `STR(`FP), total);
        $finish;
    end
endmodule
