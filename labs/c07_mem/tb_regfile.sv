`timescale 1ns/1ps
module tb_regfile;
    logic        clk = 1'b0;
    logic        we;
    logic [4:0]  waddr, raddr1, raddr2;
    logic [31:0] wdata, rdata1, rdata2;      // 不带旁路的那一份
    logic [31:0] bdata1, bdata2;             // 带旁路的那一份
    logic [31:0] model [32];                 // 参考模型：一个普通数组
    int          errors = 0;

    regfile #(.BYPASS(1'b0)) dut   (.*);
    regfile #(.BYPASS(1'b1)) dut_b (.clk, .we, .waddr, .wdata, .raddr1, .rdata1(bdata1), .raddr2, .rdata2(bdata2));

    always #5 clk = ~clk;

    initial begin
        $dumpfile("build/regfile.vcd");
        $dumpvars(0, tb_regfile);
        for (int i = 0; i < 32; i++) model[i] = 32'd0;
        // 先把 32 个寄存器都写一遍（包括 x0），让里面没有 x
        for (int i = 0; i < 32; i++) begin
            @(negedge clk) we = 1'b1; waddr = i[4:0]; wdata = 32'h1000_0000 + i;
            if (i != 0) model[i] = wdata;
        end
        // 随机读写 3000 拍
        repeat (3000) begin
            @(negedge clk);
            we = 1'($urandom); waddr = 5'($urandom); wdata = $urandom;
            raddr1 = 5'($urandom); raddr2 = 5'($urandom);
            #1;
            // 不带旁路：读到的是时钟沿之前的旧值
            if (rdata1 !== model[raddr1] || rdata2 !== model[raddr2]) errors++;
            // 带旁路：如果读的正是这一拍要写的寄存器（且不是 x0），读到新值
            if (bdata1 !== ((we && waddr != 0 && waddr == raddr1) ? wdata : model[raddr1])) errors++;
            if (bdata2 !== ((we && waddr != 0 && waddr == raddr2) ? wdata : model[raddr2])) errors++;
            @(posedge clk);
            if (we && waddr != 0) model[waddr] = wdata;
        end
        if (errors != 0) $fatal(1, "regfile：%0d 处不对", errors);
        // 专门看一眼 x0
        @(negedge clk) we = 1'b1; waddr = 5'd0; wdata = 32'hDEAD_BEEF; raddr1 = 5'd0;
        @(negedge clk);
        if (rdata1 !== 32'd0 || bdata1 !== 32'd0) $fatal(1, "x0 必须恒为 0");
        $display("PASS  regfile：3000 拍随机读写，x0 恒为 0");
        $finish;
    end
endmodule
