// 题目和标准答案来自汇编器（immvec.py 写出 build/immvec.txt）：同一个立即数，汇编器负责拆，电路负责拼
`timescale 1ns / 1ps
module tb_immgen;
    logic [31:0] insn, want, imm;
    logic [2:0]  fmt;
    integer      f, n, got;

    immgen dut (.insn(insn[31:7]), .fmt(fmt), .imm(imm));

    initial begin
        f = $fopen("build/immvec.txt", "r");
        if (f == 0) $fatal(1, "FAIL  immgen：没有 build/immvec.txt，请用 make sim-immgen 运行");
        n = 0;
        got = $fscanf(f, "%h %h %h", fmt, insn, want);
        while (got == 3) begin
            #1;
            if (imm !== want) begin
                $display("FAIL  immgen：第 %0d 条，格式 %0d，指令 %h：立即数应为 %h，电路给出 %h", n + 1, fmt, insn, want, imm);
                $fatal(1);
            end
            n = n + 1;
            got = $fscanf(f, "%h %h %h", fmt, insn, want);
        end
        $display("PASS  immgen：%0d 条指令的立即数都和汇编器一致", n);
        $finish;
    end
endmodule
