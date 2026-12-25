// 逐条喂指令，把译码器和 ALU 的回答写进文件；对不对由 judge.py 去比。
//   +in=文件   每行三个十六进制数：指令、rs1 的值、rs2 的值
//   +out=文件  每行：illegal writes uses_rs1 uses_rs2 y
module tb_exec;
    timeunit 1ns; timeprecision 1ns;

    logic [31:0] insn, rs1_data, rs2_data, y;
    logic        illegal, writes, uses_rs1, uses_rs2;
    exec_path dut (.*);

    string in_name, out_name;
    int    fi, fo, n;

    initial begin
        if (!$value$plusargs("in=%s", in_name) || !$value$plusargs("out=%s", out_name)) $fatal(1, "要给 +in= 和 +out=");
        fi = $fopen(in_name, "r");
        fo = $fopen(out_name, "w");
        if (fi == 0 || fo == 0) $fatal(1, "打不开文件");
        n = 0;
        while ($fscanf(fi, "%h %h %h", insn, rs1_data, rs2_data) == 3) begin
            #1;
            $fdisplay(fo, "%b %b %b %b %h", illegal, writes, uses_rs1, uses_rs2, y);
            n++;
        end
        $fclose(fi);
        $fclose(fo);
        $finish(0);
    end
endmodule
