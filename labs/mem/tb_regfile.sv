// 寄存器堆：同时例化带旁路、不带旁路的两份，先走几步固定的，再随机读写 3000 个周期
`timescale 1ns/1ps
module tb_regfile;
    logic        clk = 1'b0;
    logic        we;
    logic [4:0]  waddr, raddr1, raddr2;
    logic [31:0] wdata;
    logic [31:0] rdata1, rdata2;        // 不带旁路
    logic [31:0] bdata1, bdata2;        // 带旁路
    logic [31:0] model [32];            // 参考模型：一个普通数组
    logic [4:0]  wr_reg;
    int          errors = 0, same_reg = 0;

    regfile #(.BYPASS(1'b0)) dut   (.*);
    regfile #(.BYPASS(1'b1)) dut_b (.clk, .we, .waddr, .wdata, .raddr1, .rdata1(bdata1), .raddr2, .rdata2(bdata2));

    always #5 clk = ~clk;

    task automatic same(input string who, input logic [4:0] a, input logic [31:0] got, input logic [31:0] want);
        if (got !== want) begin
            errors++;
            if (errors <= 3) $display("FAIL  %0t ps，%s读 x%0d：得到 %h，应当是 %h", $time, who, a, got, want);
        end
    endtask

    // 带旁路的那一份：读的正是这个周期要写的寄存器（x0 除外），应当马上得到新值
    function automatic logic [31:0] fresh(input logic w, input logic [4:0] wa, input logic [31:0] d,
                                          input logic [4:0] ra, input logic [31:0] old);
        fresh = (w && wa != 5'd0 && wa == ra) ? d : old;
    endfunction

    task automatic cyc(input logic w, input logic [4:0] wa, input logic [31:0] d, input logic [4:0] r1, input logic [4:0] r2);
        @(negedge clk);
        we = w; waddr = wa; wdata = d; raddr1 = r1; raddr2 = r2;
        if (w && wa == r1) same_reg++;
        #1;                                       // 读是异步的，不用等时钟沿
        same("不带旁路，", r1, rdata1, model[r1]);
        same("不带旁路，", r2, rdata2, model[r2]);
        same("带旁路，",   r1, bdata1, fresh(w, wa, d, r1, model[r1]));
        same("带旁路，",   r2, bdata2, fresh(w, wa, d, r2, model[r2]));
        @(posedge clk);
        if (w && wa != 5'd0) model[wa] = d;
        #1;                                       // 沿之后，存储单元已经更新
        same("不带旁路，", r1, rdata1, model[r1]);
        same("不带旁路，", r2, rdata2, model[r2]);
    endtask

    initial begin
        $dumpfile("build/regfile.vcd");
        $dumpvars(0, tb_regfile);
        we = 1'b0; waddr = '0; wdata = '0; raddr1 = '0; raddr2 = '0;
        model[0] = 32'd0;
        cyc(1, 5'd5, 32'h1111_1111, 5'd0, 5'd0);
        cyc(1, 5'd5, 32'h2222_2222, 5'd5, 5'd0);         // 写 x5 的同时读 x5
        cyc(0, 5'd0, 32'h0000_0000, 5'd5, 5'd0);
        cyc(1, 5'd0, 32'hDEAD_BEEF, 5'd0, 5'd5);         // 写 x0：读出来必须还是 0
        cyc(0, 5'd0, 32'h0000_0000, 5'd0, 5'd5);
        for (int i = 0; i < 32; i++) cyc(1, 5'(i), 32'h1000_0000 + i, 5'd0, 5'd0);     // 全部写一遍，去掉 x
        repeat (3000) begin
            wr_reg = 5'($urandom);
            // 随便选的话，32 次里才有 1 次读写同一个寄存器；最容易出错的正是这种情形，所以让它多出现
            cyc(1'($urandom), wr_reg, $urandom, ($urandom % 4 == 0) ? wr_reg : 5'($urandom), 5'($urandom));
        end
        if (errors != 0) $fatal(1, "regfile：共 %0d 处不对", errors);
        $display("PASS  regfile：3000 个周期随机读写，其中 %0d 次边写边读同一个寄存器", same_reg);
        $finish;
    end
endmodule
