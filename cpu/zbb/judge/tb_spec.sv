// 逐条喂指令给规范 zbb_spec，把它的回答写进文件；对不对由 judge.py 去比。参数和 tb_exec.sv 一样
module tb_spec;
    timeunit 1ns; timeprecision 1ns;

    logic [31:0] insn, a, b, value;
    logic        hit, uses_rs2;
    zbb_spec dut (.*);

    string in_name, out_name;
    int    fi, fo;

    initial begin
        if (!$value$plusargs("in=%s", in_name) || !$value$plusargs("out=%s", out_name)) $fatal(1, "要给 +in= 和 +out=");
        fi = $fopen(in_name, "r");
        fo = $fopen(out_name, "w");
        if (fi == 0 || fo == 0) $fatal(1, "打不开文件");
        while ($fscanf(fi, "%h %h %h", insn, a, b) == 3) begin
            #1;
            $fdisplay(fo, "%b %b %h", hit, uses_rs2, value);
        end
        $fclose(fi);
        $fclose(fo);
        $finish(0);
    end
endmodule
