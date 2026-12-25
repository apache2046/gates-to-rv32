// 用 SystemVerilog 写的 lock-step 测试台。标准答案来自 iss/ 里的指令集模拟器，它是 C++ 写的，经 DPI-C 来调用：
// 处理器每退休一条指令，模拟器也走一步，五项结果当场比较。
//   make dpi-sum        运行一个程序；BUG=、DUT= 照常能用
//   make dpi            好的处理器要通过，改坏的要抓住
`timescale 1ns/1ps
module tb_dpi;
    // 这三个函数的身体在 ref_dpi.cpp 里
    import "DPI-C" function int    ref_load(input string path);           // 装入程序，返回 0 是失败
    import "DPI-C" function void   ref_step(output int unsigned pc, insn, rd, rd_data, next_pc);
    import "DPI-C" function string ref_text(input int unsigned pc, insn); // 反汇编

    logic            clk = 1'b0;
    logic            rst = 1'b1;
    logic            halt, illegal, finished;
    logic [31:0]     exit_code;
    rv_pkg::retire_t ret;

    machine sys (.*);

    always #5 clk = ~clk;

    int          cycles = 0, insns = 0;
    int unsigned pc, insn, rd, rd_data, next_pc;                          // 参考模型给出的答案
    string       path;

    initial begin
        void'($value$plusargs("hex=%s", path));
        if (ref_load(path) == 0) stop_run("参考模型装不进这个程序");
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
    end

    always @(posedge clk) if (!rst) begin
        cycles++;
        if (ret.valid) begin
            insns++;
            ref_step(pc, insn, rd, rd_data, next_pc);                     // 参考模型也走一步
            if (halt) next_pc = ret.next_pc;                              // 停机的那条没有下一条，不比
            if ({ret.pc, ret.insn, 32'(ret.rd), ret.rd_data, ret.next_pc}
                !== {pc, insn, rd, rd_data, next_pc}) begin
                stop_run($sformatf("第 %0d 条指令不一致：%s", insns, ref_text(pc, insn)));
                show("参考模型", pc, insn, rd, rd_data, next_pc);
                show("处理器  ", ret.pc, ret.insn, 32'(ret.rd), ret.rd_data, ret.next_pc);
            end else if (halt || finished) begin
                $display("PASS  %0d 条指令，和参考模型逐条一致", insns);
                $finish(0);
            end
        end
        if (illegal) stop_run("处理器报告非法指令");
        if (cycles == 200_000) stop_run("超时");
    end

    function automatic void show(input string who, input int unsigned pc, insn, rd, rd_data, next_pc);
        $display("      %s  pc %08x  insn %08x  x%0d = %08x  next_pc %08x",
                 who, pc, insn, rd, rd_data, next_pc);
    endfunction

    function automatic void stop_run(input string why);
        $display("FAIL  %s", why);
        $finish(0);
    endfunction
endmodule
