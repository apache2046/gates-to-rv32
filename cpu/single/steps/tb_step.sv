// “逐步点亮”用的小测试台：一片 1 KiB 的存储器，一直跑到 ebreak，每个周期打印一行经过。
// 对错由 run.py 判：它拿同一个程序在模拟器上跑一遍，一条一条地比。
//   +hex=文件    程序
//   +r10=64      先给 x10 放好初值 0x64（第一步的处理器还没有能装常数的指令，只好由测试台代劳）
`timescale 1ns/1ps
module tb_step;
    logic        clk = 1'b0, rst = 1'b1, halt;
    logic [31:0] imem_addr, imem_rdata, dmem_addr, dmem_wdata, dmem_rdata;
    logic [3:0]  dmem_wstrb;
    logic [31:0] mem [256];

    core_step dut (.*);

    always #5 clk = ~clk;
    assign imem_rdata = mem[imem_addr[9:2]];
    assign dmem_rdata = mem[dmem_addr[9:2]];
    always @(posedge clk)
        for (int i = 0; i < 4; i++)
            if (dmem_wstrb[i]) mem[dmem_addr[9:2]][8*i +: 8] <= dmem_wdata[8*i +: 8];

    // 每行：pc 机器码 写了哪个寄存器 写进去的值 写了哪个地址 哪几个字节 数据
    int cycles = 0;
    always @(posedge clk) if (!rst) begin
        cycles++;
        $display("S %h %h %0d %h %h %b %h", dut.pc, dut.insn, dut.u_regs.we ? dut.u_regs.waddr : 5'd0,
                 dut.u_regs.wdata, dmem_addr, (^dmem_wstrb === 1'bx) ? 4'b0 : dmem_wstrb, dmem_wdata);
        if (halt || cycles == 500) $finish(0);
    end

    string       hex_file;
    logic [31:0] value;
    initial begin
        for (int i = 0; i < 256; i++) mem[i] = 32'd0;
        void'($value$plusargs("hex=%s", hex_file));
        $readmemh(hex_file, mem);
        for (int r = 1; r < 32; r++)
            if ($value$plusargs($sformatf("r%0d=%%h", r), value)) dut.u_regs.regs[r] = value;
        $dumpfile("build/step.vcd");
        $dumpvars(0, tb_step);
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
    end
endmodule
