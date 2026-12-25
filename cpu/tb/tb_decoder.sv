// 把一个程序的每条指令依次喂给译码器，打印它给出的控制信号（make decode-名字）。
// 每行：D 机器码，然后依次是 ctrl_t 的各个成员，最后是立即数。由 ctrltab.py 排成好读的表。
`timescale 1ns/1ps
module tb_decoder;
    logic [31:0]   insn, imm, word;
    rv_pkg::ctrl_t ctrl;
    string         hex_file;
    int            fhex;

    decoder dut (.*);

    initial begin
        if (!$value$plusargs("hex=%s", hex_file)) $fatal(1, "用 +hex=文件 指定程序");
        fhex = $fopen(hex_file, "r");
        if (fhex == 0) $fatal(1, "打不开 %s", hex_file);
        while ($fscanf(fhex, "%h", word) == 1) begin
            insn = word;
            #1;
            $display("D %08x %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %08x", insn,
                     ctrl.reg_we, ctrl.uses_rs1, ctrl.uses_rs2, ctrl.a_sel, ctrl.b_sel, ctrl.alu_op, ctrl.wb_sel,
                     ctrl.mem_re, ctrl.mem_we, ctrl.branch, ctrl.jump, ctrl.jalr, ctrl.halt, ctrl.illegal, imm);
            if (insn == 32'h0010_0073) break;          // ebreak 之后是数据，不再往下译
        end
        $finish(0);
    end
endmodule
