// 给时空图记账的监视模块（只看不动），用法和双发射的 pipelog.sv 一样：
//   +pipe=文件     每条指令离开处理器时写一行：流水号 pc 机器码 取指 派遣 开始算 发请求 算完 提交 作废 异常
//                  没有到过的写 0；周期从 1 数起。“发请求”只有真的去读存储器的取数才有，从队列里拿值的写 -1
//   +state=文件    每个周期把重命名表、reservation station、访存队列、ROB 和总线上的内容各写几行，给手算的例子对答案
`timescale 1ns/1ps
module ooolog (input logic clk, input logic rst);
    string pipe_file, state_file;
    int    f = 0, g = 0, cycle = 0, seq = 0;
    initial begin
        if ($value$plusargs("pipe=%s", pipe_file))   f = $fopen(pipe_file, "w");
        if ($value$plusargs("state=%s", state_file)) g = $fopen(state_file, "w");
    end

    // 每条在途的指令记在 [流水号 % 256] 这一格；at 是 ROB 的每一项里装着几号指令
    logic [31:0] i_pc [256], i_insn [256];
    int          t_f [256], t_d [256], t_x [256], t_m [256], t_c [256];
    int          at [64], q [32], nq = 0;

    task automatic done(input int s, input int commit, input int dead, input int trap);
        $fdisplay(f, "%0d %08x %08x %0d %0d %0d %0d %0d %0d %0d %0d", s, i_pc[s % 256], i_insn[s % 256], t_f[s % 256], t_d[s % 256], t_x[s % 256],
                  t_m[s % 256], t_c[s % 256], commit, dead, trap);
    endtask
    task automatic arrive(input logic [31:0] pc, input logic [31:0] insn, input logic dead);
        i_pc[seq % 256]   = pc;
        i_insn[seq % 256] = insn;
        t_f[seq % 256]    = cycle;
        t_d[seq % 256]    = 0;
        t_x[seq % 256]    = 0;
        t_m[seq % 256]    = 0;
        t_c[seq % 256]    = 0;
        if (dead) done(seq, 0, cycle, 0);
        else begin
            q[nq] = seq;
            nq++;
        end
        seq++;
    endtask

`define D tb_cpu.sys.dut
    always @(posedge clk) if (!rst) begin
        int left, first;
        cycle = cycle + 1;
        if (g != 0) state();
        if (f != 0) begin
            if (`D.perf.count) $fdisplay(f, "C %0d %0d %0d", cycle, `D.perf.why0, `D.perf.why1);
            // 开始算、算完
            if (`D.x_go[0]) t_x[at[`D.x_id[0]] % 256] = cycle;
            if (`D.x_go[1]) t_x[at[`D.x_id[1]] % 256] = cycle;
            if (`D.md_go && t_x[at[`D.md_id] % 256] == 0) t_x[at[`D.md_id] % 256] = cycle;
            if (`D.u_lsq.ag) t_x[at[`D.u_lsq.id[`D.u_lsq.ai]] % 256] = cycle;
            if (`D.u_lsq.ld_fire) t_m[at[`D.u_lsq.id[`D.u_lsq.li]] % 256] = cycle;
            if (`D.u_lsq.fw)      t_m[at[`D.u_lsq.id[`D.u_lsq.li]] % 256] = -1;
            for (int b = 0; b < 4; b++)
                if (`D.cdb_v[b]) t_c[at[`D.cdb_id[b]] % 256] = cycle;
            if (`D.sd_v) t_c[at[`D.sd_id] % 256] = cycle;
            // 提交，然后才轮到作废
            first = int'(`D.go0) + int'(`D.go1);
            if (`D.go0) done(at[`D.head], cycle, 0, 0);
            if (`D.go1) done(at[`D.head1], cycle, 0, 0);
            if (`D.trap && !`D.take_irq) begin
                done(at[`D.head], cycle, 0, 1);
                first = 1;
            end
            if (`D.flush) begin
                left = int'(`D.used) - first;
                for (int k = 0; k < left; k++) done(at[(int'(`D.head) + first + k) % `D.ROB], 0, cycle, 0);
                for (int i = 0; i < nq; i++) done(q[i], 0, cycle, 0);
                nq = 0;
            end else begin
                for (int k = 0; k < int'(`D.pop); k++) begin
                    at[(int'(`D.tail) + k) % `D.ROB] = q[k];
                    t_d[q[k] % 256] = cycle;
                end
                for (int i = int'(`D.pop); i < nq; i++) q[i - int'(`D.pop)] = q[i];
                nq = nq - int'(`D.pop);
            end
            if (`D.fetch) begin
                if (`D.v0) arrive(`D.f0.pc, `D.f0.insn, `D.flush);
                if (`D.v1) arrive(`D.f1.pc, `D.f1.insn, `D.flush);
            end
        end
    end

    // ── 这个周期开始时，几张表里各有什么 ──
    task automatic state();
        id_ex_t e;
        int     i;
        $fdisplay(g, "@ %0d", cycle);
        for (int k = 0; k < int'(`D.used); k++) begin                     // R 项 pc 算完没有 写哪个寄存器 值
            i = (int'(`D.head) + k) % `D.ROB;
            $fdisplay(g, "R %0d %08x %0d %0d %08x", i, `D.rob_pc[i], `D.rob_done[i], `D.rob_we[i] ? int'(`D.rob_rd[i]) : 0, `D.rob_val[i]);
        end
        for (int r = 1; r < 32; r++)                                      // T 寄存器 项
            if (`D.u_rat.waiting[r]) $fdisplay(g, "T %0d %0d", r, `D.u_rat.map[r]);
        for (int n = 0; n < `D.RS; n++)                                   // I 格 项 pc 两个操作数：到了没有 等谁 值
            if (`D.u_rs.v[n]) begin
                e = `D.u_rs.x[n];
                $fdisplay(g, "I %0d %0d %08x %0d %0d %08x %0d %0d %08x", n, `D.u_rs.id[n], e.pc, `D.u_rs.ra[n], `D.u_rs.ta[n], `D.u_rs.a[n], `D.u_rs.rb[n], `D.u_rs.tb[n], `D.u_rs.b[n]);
            end
        for (int n = 0; n < `D.MDRS; n++)
            if (`D.u_rs_md.v[n]) begin
                e = `D.u_rs_md.x[n];
                $fdisplay(g, "M %0d %0d %08x %0d %0d %08x %0d %0d %08x", n, `D.u_rs_md.id[n], e.pc, `D.u_rs_md.ra[n], `D.u_rs_md.ta[n], `D.u_rs_md.a[n], `D.u_rs_md.rb[n], `D.u_rs_md.tb[n], `D.u_rs_md.b[n]);
            end
        for (int k = 0; k < int'(`D.u_lsq.cnt); k++) begin                // L 格 项 pc 存数 地址算好没有 地址 请求发了没有 完成没有 两个操作数
            i = (int'(`D.u_lsq.head) + k) % `D.LSQ;
            e = `D.u_lsq.x[i];
            $fdisplay(g, "L %0d %0d %08x %0d %0d %08x %0d %0d %0d %0d %08x %0d %0d %08x", i, `D.u_lsq.id[i], e.pc, `D.u_lsq.we[i], `D.u_lsq.ak[i], `D.u_lsq.addr[i], `D.u_lsq.sent[i],
                      `D.u_lsq.fin[i], `D.u_lsq.ra[i], `D.u_lsq.ta[i], `D.u_lsq.a[i], `D.u_lsq.rb[i], `D.u_lsq.tb[i], `D.u_lsq.b[i]);
        end
        for (int b = 0; b < 4; b++)                                       // B 总线 项 值
            if (`D.cdb_v[b]) $fdisplay(g, "B %0d %0d %08x", b, `D.cdb_id[b], `D.cdb_val[b]);
        $fdisplay(g, "E %0d %0d %0d %0d", int'(`D.go0) + int'(`D.go1), `D.flush, `D.trap, `D.pop);        // E 提交几条 清空 引发异常 派遣几条
    endtask
`undef D
endmodule
