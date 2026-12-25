// 流水线的观察口：每个周期往 +pipe=文件 里写一行，记下五段里各是哪条指令、正在用什么值。只看不动，不影响处理器。
// tools/pipeview.py 把它连成时空图，tools/pipestat.py 用它给每个周期记账。
//
// 一行的样子（数都是十六进制，周期号除外）：
//   周期 IF 有效 pc  ID 有效 pc 读到的rs1 读到的rs2  EX 有效 pc 用的rs1 用的rs2 结果
//        MEM 有效 pc 地址或结果 送往WB的值  WB 有效 pc rd 写回的值
//        HZ stall flush 改向 目标地址  FW 四个标志：rs1 来自 MEM、rs1 来自 WB、rs2 来自 MEM、rs2 来自 WB
module pipeview (
    input logic clk,
    input logic rst
);
`define D tb_cpu.sys.dut
    string file;
    int    f = 0, cycle = 0;
    logic  use1, use2;

    initial if ($value$plusargs("pipe=%s", file)) f = $fopen(file, "w");

    // 给波形看的：五段里各是程序的第几条指令，从 1 数起，0 是 bubble（make pipewave-名字）。
    // 级间寄存器是结构体，在波形文件里是几百位连成的一长串，没法看
    logic [9:0] if_no, id_no, ex_no, mem_no, wb_no;
    assign if_no  = `D.stopped       ? 10'd0 : `D.pc[11:2] + 10'd1;
    assign id_no  = !`D.if_id.valid  ? 10'd0 : `D.if_id.pc[11:2] + 10'd1;
    assign ex_no  = !`D.id_ex.valid  ? 10'd0 : `D.id_ex.pc[11:2] + 10'd1;
    assign mem_no = !`D.ex_mem.valid ? 10'd0 : `D.ex_mem.ret.pc[11:2] + 10'd1;
    assign wb_no  = !`D.mem_wb.valid ? 10'd0 : `D.mem_wb.ret.pc[11:2] + 10'd1;

    // 只有真的要读这个操作数，forwarding 才算数：机器码里那 5 位在有些指令里是立即数的一部分
    assign use1 = `D.id_ex.valid && `D.id_ex.ctrl.uses_rs1;
    assign use2 = `D.id_ex.valid && `D.id_ex.ctrl.uses_rs2;

    always @(posedge clk) if (!rst && f != 0) begin
        cycle = cycle + 1;
        $fwrite(f, "%0d IF %b %h",        cycle, !`D.stopped, `D.pc);
        $fwrite(f, " ID %b %h %h %h",     `D.if_id.valid, `D.if_id.pc,
                                          `D.id_rs1_data, `D.id_rs2_data);
        $fwrite(f, " EX %b %h %h %h %h",  `D.id_ex.valid, `D.id_ex.pc,
                                          `D.ex_rs1_data, `D.ex_rs2_data, `D.alu_y);
        $fwrite(f, " MEM %b %h %h %h",    `D.ex_mem.valid, `D.ex_mem.ret.pc,
                                          `D.ex_mem.result, `D.mem_wb_data);
        $fwrite(f, " WB %b %h %h %h",     `D.mem_wb.valid, `D.mem_wb.ret.pc,
                                          `D.mem_wb.ctrl.reg_we ? `D.mem_wb.rd : 5'd0,
                                          `D.mem_wb.wb_data);
        $fwrite(f, " HZ %b %b %b %h",     `D.stall, `D.kill, `D.redirect, `D.target);
        $fwrite(f, " FW %b%b%b%b\n",      use1 && `D.fwd1_mem, use1 && !`D.fwd1_mem && `D.fwd1_wb,
                                          use2 && `D.fwd2_mem, use2 && !`D.fwd2_mem && `D.fwd2_wb);
    end
`undef D
endmodule
