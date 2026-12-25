// core_trap 的观察口：和 ../pipe/pipeview.sv 一样，每个周期往 +pipe=文件 里写一行，只看不动。
// 多出来的两组写在行末：
//   TR  两位：三段全作废（进 trap 或 mret）、响应中断
//   IQ  请求 总开关 引发异常 返回      请求是三位：外部、定时器、软件（已经和 mie 相与）；总开关是 mstatus.MIE
// tools/pipeview.py 认得 TR，用它画时空图；timeline.py 和 latency.py 两组都用。
module trapview (
    input logic clk,
    input logic rst
);
`define D tb_cpu.sys.dut
    string file;
    int    f = 0, cycle = 0;
    logic  use1, use2;

    initial if ($value$plusargs("pipe=%s", file)) f = $fopen(file, "w");

    assign use1 = `D.id_ex.valid && `D.id_ex.ctrl.uses_rs1;
    assign use2 = `D.id_ex.valid && `D.id_ex.ctrl.uses_rs2;

    always @(posedge clk) if (!rst && f != 0) begin
        cycle = cycle + 1;
        $fwrite(f, "%0d IF %b %h",        cycle, !`D.stopped, `D.pc);
        $fwrite(f, " ID %b %h %h %h",     `D.if_id.valid, `D.if_id.pc, `D.id_rs1_data, `D.id_rs2_data);
        $fwrite(f, " EX %b %h %h %h %h",  `D.id_ex.valid, `D.id_ex.pc, `D.ex_rs1_data, `D.ex_rs2_data, `D.alu_y);
        $fwrite(f, " MEM %b %h %h %h",    `D.ex_mem.valid, `D.ex_mem.ret.pc, `D.ex_mem.result, `D.mem_wb_data);
        $fwrite(f, " WB %b %h %h %h",     `D.mem_wb.valid, `D.mem_wb.ret.pc,
                                          (`D.mem_wb.ctrl.reg_we ? `D.mem_wb.rd : 5'd0), `D.mem_wb.wb_data);
        $fwrite(f, " HZ %b %b %b %h",     `D.stall, `D.kill, `D.redirect, `D.target);
        $fwrite(f, " FW %b%b%b%b",        use1 && `D.fwd1_mem, use1 && !`D.fwd1_mem && `D.fwd1_wb,
                                          use2 && `D.fwd2_mem, use2 && !`D.fwd2_mem && `D.fwd2_wb);
        $fwrite(f, " TR %b%b",            `D.flush_all, `D.take_irq);
        $fwrite(f, " IQ %b%b%b %b %b %b\n", `D.irq_external && `D.u_csr.meie, `D.irq_timer && `D.u_csr.mtie,
                                          `D.irq_software && `D.u_csr.msie, `D.u_csr.st_mie, `D.take_exc, `D.do_mret);
    end
`undef D
endmodule
