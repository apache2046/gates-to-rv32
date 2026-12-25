// 给时空图记账的监视模块（只看不动）：每条指令离开流水线时写一行，说它在哪个周期进入哪一段。
//   +pipe=文件     每行：流水号 pc 机器码 取指 译码 执行 访存 写回 作废 异常     没有到过的段写 0；周期从 1 数起
//                  另外每个周期一行：C 周期 0 号槽的原因 1 号槽的原因               编号见 dual_types.sv 的 why_t，0 是装了指令
// 办法是养一条“影子流水线”：处理器里的指令走一步，影子里的流水号也走一步。每一步都核对两边的 pc，对不上就报错。
`timescale 1ns/1ps
module pipelog (input logic clk, input logic rst);
    string file_name;
    int    f = 0, cycle = 0, seq = 0;
    initial if ($value$plusargs("pipe=%s", file_name)) f = $fopen(file_name, "w");

    // 每条在途的指令记在 [流水号 % 64] 这一格
    logic [31:0] i_pc [64], i_insn [64];
    int          t_if [64], t_id [64], t_ex [64], t_mem [64];

    // 影子流水线：各处装的是流水号，-1 表示空
    int q [32];                                    // 取指队列
    int nq = 0;
    int ex0 = -1, ex1 = -1, mem0 = -1, mem1 = -1;

    // 一条指令的结局：写回（wb 是周期），或者作废（dead 是周期）
    task automatic done(input int s, input int wb, input int dead, input int trap);
        if (s >= 0)
            $fdisplay(f, "%0d %08x %08x %0d %0d %0d %0d %0d %0d %0d", s, i_pc[s % 64], i_insn[s % 64], t_if[s % 64], t_id[s % 64],
                      t_ex[s % 64], t_mem[s % 64], wb, dead, trap);
    endtask
    task automatic same(input int s, input logic valid, input logic [31:0] pc);
        if ((s >= 0) != valid || (valid && i_pc[s % 64] != pc)) $fatal(1, "pipelog：影子流水线和处理器对不上，第 %0d 个周期", cycle);
    endtask
    task automatic arrive(input logic [31:0] pc, input logic [31:0] insn, input logic dead);
        i_pc[seq % 64]   = pc;
        i_insn[seq % 64] = insn;
        t_if[seq % 64]   = cycle;
        t_id[seq % 64]   = 0;
        t_ex[seq % 64]   = 0;
        t_mem[seq % 64]  = 0;
        if (dead) done(seq, 0, cycle, 0);
        else begin
            q[nq] = seq;
            nq++;
        end
        seq++;
    endtask

`define D tb_cpu.sys.dut
    always @(posedge clk) if (!rst && f != 0) begin
        int n;
        cycle = cycle + 1;
        if (`D.perf.count) $fdisplay(f, "C %0d %0d %0d", cycle, `D.perf.why0, `D.perf.why1);
        same(ex0,  `D.id_ex0.valid,  `D.id_ex0.pc);
        same(ex1,  `D.id_ex1.valid,  `D.id_ex1.pc);
        same(mem0, `D.ex_mem0.valid, `D.ex_mem0.pc);
        same(mem1, `D.ex_mem1.valid, `D.ex_mem1.pc);

        // MEM → WB
        if (!`D.mem_hold) begin
            done(mem0, `D.take_irq ? 0 : cycle + 1, `D.take_irq ? cycle : 0, int'(`D.exc0));
            done(mem1, `D.trap0 ? 0 : cycle + 1,    `D.trap0 ? cycle : 0,    int'(`D.exc1));
            mem0 = -1;
            mem1 = -1;
        end
        // EX → MEM
        if (`D.flush_all) begin
            done(ex0, 0, cycle, 0);
            done(ex1, 0, cycle, 0);
            ex0 = -1;
            ex1 = -1;
        end else if (!`D.ex_hold) begin
            mem0 = ex0;
            if (`D.wrong0) begin done(ex1, 0, cycle, 0); mem1 = -1; end
            else           mem1 = ex1;
            ex0 = -1;
            ex1 = -1;
            if (mem0 >= 0) t_mem[mem0 % 64] = cycle + 1;
            if (mem1 >= 0) t_mem[mem1 % 64] = cycle + 1;
        end
        // ID → EX
        n = int'(`D.pop);
        if (`D.kill) begin
            for (int i = 0; i < nq; i++) done(q[i], 0, cycle, 0);
            nq = 0;
        end else if (n > 0) begin
            ex0 = q[0];
            ex1 = (n == 2) ? q[1] : -1;
            for (int k = 0; k < n; k++) begin
                t_id[q[k] % 64] = cycle;
                t_ex[q[k] % 64] = cycle + 1;
            end
            for (int i = n; i < nq; i++) q[i - n] = q[i];
            nq = nq - n;
        end
        // IF → 取指队列
        if (`D.fetch) begin
            if (`D.v0) arrive(`D.f0.pc, `D.f0.insn, `D.kill);
            if (`D.v1) arrive(`D.f1.pc, `D.f1.insn, `D.kill);
        end
    end
`undef D
endmodule
