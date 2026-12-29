// 和 asic/power/tb/tb_gl.sv 一起编译的第二个顶层：处理器跑程序时，把寄存器堆五组输入每个周期记一行
`define RF tb_gl.dut.dut.u_regs
module rf_trace;
    int f;
    string name;
    initial begin
        if (!$value$plusargs("trace=%s", name)) name = "trace.txt";
        f = $fopen(name, "w");
    end
    always @(negedge tb_gl.clk) if (tb_gl.rst === 1'b0)
        $fdisplay(f, "%b %h %h %h %h", `RF.we, `RF.waddr, `RF.wdata, `RF.raddr1, `RF.raddr2);
endmodule
