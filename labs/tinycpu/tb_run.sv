// 在处理器上运行一段程序，每执行一条打印一行。由 make run-NAME 调用。
//   +prog=build/sum.hex      程序
//   +max=4                   只看前 4 个周期（不写就一直跑到停机）
//   +trace=build/sum.trace   另外留一份记录，给 tinyemu.py 逐条对照
`timescale 1ns/1ps
module tb_run;
    logic       clk = 1'b0, rst = 1'b1;
    logic [3:0] pc;
    logic [7:0] insn;
    logic       out_valid;
    logic [7:0] out_data;
    logic [7:0] rom [16];
    logic [7:0] r0, r1, r2, r3;             // 只是给波形看的：四个寄存器各拉一根线出来
    logic [3:0] pc0;                        // 沿之前的 PC、指令和寄存器
    logic [7:0] insn0;
    logic [7:0] old [4];
    string      prog, trace, what, outs = "没有";
    int         max, fd = 0, n = 0;
    bit         partly;

    tinycpu dut (.*);
    assign insn = rom[pc];                  // 程序 ROM：异步读，给出 pc 当拍就有指令
    assign {r0, r1, r2, r3} = {dut.r[0], dut.r[1], dut.r[2], dut.r[3]};
    always #5 clk = ~clk;

    function automatic string dis(input logic [7:0] i);
        case (i[7:6])
            2'b00:   dis = $sformatf("set r%0d, %0d", i[5:4], i[3:0]);
            2'b01:   dis = $sformatf("add r%0d, r%0d, r%0d", i[5:4], i[3:2], i[1:0]);
            2'b10:   dis = $sformatf("out r%0d", i[1:0]);
            default: dis = $sformatf("jne r%0d, %0d", i[1:0], i[5:2]);
        endcase
    endfunction

    // 往“改了什么”里添一句，两句之间用逗号隔开
    task automatic note(input string s);
        what = (what == "") ? s : {what, "，", s};
    endtask

    initial begin
        if (!$value$plusargs("prog=%s", prog)) $fatal(1, "要用 +prog= 指定程序");
        partly = $value$plusargs("max=%d", max) != 0;
        if (!partly) max = 1000;
        if ($value$plusargs("trace=%s", trace)) fd = $fopen(trace, "w");
        $readmemh(prog, rom);
        $dumpfile("build/run.vcd");
        $dumpvars(0, tb_run);
        repeat (2) @(negedge clk);
        rst = 1'b0;
        $display("周期  PC  机器码    指令              时钟沿之后");
        do begin
            #4;                                             // 沿之前：记下现在的样子
            pc0 = pc;
            insn0 = insn;
            for (int i = 0; i < 4; i++) old[i] = dut.r[i];
            @(posedge clk);
            #1;                                             // 沿之后：看看改了什么
            n++;
            what = "";
            for (int i = 0; i < 4; i++)
                if (dut.r[i] !== old[i]) note($sformatf("r%0d = %0d", i, dut.r[i]));
            if (what == "" && !insn0[7]) note($sformatf("r%0d 还是 %0d", insn0[5:4], dut.r[insn0[5:4]]));
            if (out_valid) begin
                note($sformatf("送出 %0d", out_data));
                outs = (outs == "没有") ? $sformatf("%0d", out_data) : {outs, $sformatf(" %0d", out_data)};
            end
            if ($isunknown(pc))              note("下一个 PC 是 x");
            else if (pc === pc0)             note("跳到自己：停机");
            else if (pc !== pc0 + 4'd1)      note($sformatf("跳到 %0d", pc));
            else if (insn0[7:6] == 2'b11)    note("不跳");
            else if (what == "")             note("什么也没有发生");
            $display("%4d  %2d  %b  %-16s  %s", n, pc0, insn0, dis(insn0), what);
            if (fd != 0) $fdisplay(fd, "%0d %0d %0d %0d %0d %0d %s", pc0, r0, r1, r2, r3, pc, out_valid ? $sformatf("%0d", out_data) : "-");
            @(negedge clk);
        end while (pc !== pc0 && !$isunknown(pc) && n < max);
        if (pc === pc0)   $display("停机：共 %0d 个周期，送出的数：%s", n, outs);
        else if (partly)  $display("看了 %0d 个周期，送出的数：%s", n, outs);
        else if (n < max) $fatal(1, "第 %0d 个周期之后 PC 变成了 x：下一条是哪一条，谁也不知道", n);
        else              $fatal(1, "跑了 %0d 个周期还没有停机，送出的数：%s", n, outs.len() > 40 ? {outs.substr(0, 39), " …"} : outs);
        $finish;
    end
endmodule
