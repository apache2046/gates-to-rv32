// 挂在 core_sys 上的观察口：只看不动，每个周期往 sysview.log 里写一行，交给 sysview.py 画时空图。
// bind 的意思是“把这个模块放进每一个 core_sys 里去”，处理器的源文件一个字都不用改。
//
// 一行的格式（字段用空格隔开，地址是十六进制）：
//   周期  F 有效 地址 收进队列  Q 个数 用掉几个  D 有效 pc 机器码 走  X 有效 pc 走 等操作数 等除法 来源1 来源2
//         M 有效 pc 机器码 走 生效 改向 改到哪里  I 外面有中断请求 响应了  T D 段自己改向（静态预测）
// 来源：0 寄存器堆读来的，1 M 段转来的，2 W 段转来的，- 这条指令不用这个操作数
module sysview (
    input logic clk,
    input logic rst
);
    int f, t;
    initial f = $fopen("sysview.log", "w");

    string src1, src2;
    always_comb begin
        src1 = !core_sys.x.ctrl.uses_rs1 ? "-" : core_sys.from_m1 ? "1" : (core_sys.w_we && core_sys.w_rd == core_sys.x.rs1) ? "2" : "0";
        src2 = !core_sys.x.ctrl.uses_rs2 ? "-" : core_sys.from_m2 ? "1" : (core_sys.w_we && core_sys.w_rd == core_sys.x.rs2) ? "2" : "0";
    end

    always @(posedge clk) begin
        if (rst) t <= 1;
        else begin
            t <= t + 1;
            $fwrite(f, "%0d F %b %x %b Q %0d %0d D %b %x %x %b", t, core_sys.u_fetch.f2_valid, core_sys.u_fetch.f2_pc, core_sys.u_fetch.f2_fire,
                    core_sys.u_fetch.count, core_sys.u_fetch.pop, core_sys.d_valid, core_sys.d.pc, core_sys.d.raw, core_sys.d_go);
            $fwrite(f, " X %b %x %b %b %b %s %s", core_sys.x.valid, core_sys.x.pc, core_sys.x_go, core_sys.use_wait,
                    core_sys.md_slow && !core_sys.md_done, src1, src2);
            $fwrite(f, " M %b %x %x %b %b %b %x", core_sys.m.valid, core_sys.m.pc, core_sys.m.raw, core_sys.m.valid && core_sys.m_done,
                    core_sys.commit, core_sys.flush, core_sys.flush_pc);
            $fwrite(f, " I %b %b T %b\n", core_sys.irq_timer || core_sys.irq_software || core_sys.irq_external, core_sys.take_irq,
                    core_sys.u_fetch.d_turn);
        end
    end
endmodule

bind core_sys sysview u_view (.clk, .rst);
