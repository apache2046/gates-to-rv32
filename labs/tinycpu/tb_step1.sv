// 第一步的测试：PC 从 0 数起，ROM 跟着送出第 0 条、第 1 条……数到 15 再绕回 0
`timescale 1ns/1ps
module tb_step1;
    logic       clk = 1'b0, rst = 1'b1;
    logic [3:0] pc;
    logic [7:0] insn;
    logic       out_valid;
    logic [7:0] out_data;
    logic [7:0] rom [16];

    tinycpu dut (.*);
    assign insn = rom[pc];                  // 程序 ROM：异步读，给出 pc 当拍就有指令
    always #5 clk = ~clk;

    initial begin
        $readmemh("build/sum.hex", rom);
        $dumpfile("build/step1.vcd");
        $dumpvars(0, tb_step1);
        repeat (2) @(negedge clk);
        rst = 1'b0;
        for (int i = 0; i < 40; i++) begin
            #1;
            if (i < 9 || i == 16) $display("周期 %2d：pc = %2d，取到 %b", i + 1, pc, insn);
            if (i == 9) $display("……");
            if (pc !== 4'(i % 16) || insn !== rom[i % 16])
                $fatal(1, "周期 %0d：pc = %0d，应当是 %0d", i + 1, pc, i % 16);
            @(negedge clk);
        end
        $display("PASS  取指：40 个周期，每个周期取一条，数到 15 之后回到 0");
        $finish;
    end
endmodule
