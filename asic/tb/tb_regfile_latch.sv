// 锁存器版和触发器版的寄存器堆并排跑：同样的输入，每一拍末尾比较两个读口。
// 使能在 clk 为高的那半拍里故意先给一个错的值，专门考时钟门控：真的 ICG 不受影响，直接 clk & en 就会写错。
module tb_regfile_latch;
    timeunit 1ns; timeprecision 1ps;

    logic        clk = 1'b0;
    logic        we = 1'b0;
    logic [4:0]  waddr = '0, raddr1 = '0, raddr2 = '0;
    logic [31:0] wdata = '0;
    logic [31:0] a1, a2, b1, b2;
    logic        ready = 1'b0;                          // 31 个寄存器都写过一遍了，可以开始比
    int          errors = 0, fresh = 0, compared = 0;

    regfile       u_ff  (.clk, .we, .waddr, .wdata, .raddr1, .rdata1 (a1), .raddr2, .rdata2 (a2));
    regfile_latch u_lat (.clk, .we, .waddr, .wdata, .raddr1, .rdata1 (b1), .raddr2, .rdata2 (b2));

    always #5 clk = ~clk;

    task automatic drive(input logic w, input logic [4:0] wa, input logic [31:0] d, input logic [4:0] r1, input logic [4:0] r2);
        @(posedge clk);
        #1 we = ~w;                                     // 上升沿之后 1 ns：使能先是错的
        waddr = wa; wdata = d; raddr1 = r1; raddr2 = r2;
        #2 we = w;                                      // 上升沿之后 3 ns：稳定
    endtask

    always @(negedge clk) if (ready) begin
        #4;                                             // 下一个上升沿之前 1 ns，两边都应当稳定了
        compared += 2;
        if (a1 !== b1 || a2 !== b2) begin
            errors++;
            if (errors <= 3) $display("%0t：x%0d 触发器版 %h，锁存器版 %h；x%0d 触发器版 %h，锁存器版 %h", $time, raddr1, a1, b1, raddr2, a2, b2);
        end
    end

    initial if ($test$plusargs("vcd")) begin            // 波形只留开头一微秒
        $dumpfile("build/regfile_latch.vcd"); $dumpvars(0, tb_regfile_latch);
        #1000 $dumpoff;
    end

    initial begin
        logic [4:0] last, r1;
        $timeformat(-9, 0, " ns", 0);
        drive(1'b1, 5'd5, 32'h1111_1111, 5'd0, 5'd0);        // 开头三拍是固定的，看波形用：连写两次 x5，写的下一拍就读它
        drive(1'b1, 5'd5, 32'h2222_2222, 5'd5, 5'd0);
        drive(1'b0, 5'd0, 32'd0,         5'd5, 5'd0);
        for (int i = 1; i < 32; i++) drive(1'b1, 5'(i), $urandom, 5'd0, 5'd0);
        drive(1'b0, 5'd0, 32'd0, 5'd0, 5'd0);
        ready = 1'b1;
        for (int n = 0; n < 20000; n++) begin
            last = we ? waddr : 5'd0;
            r1   = ($urandom_range(3) == 0) ? last : 5'($urandom);      // 四分之一的机会读上一拍刚写的
            if (last != 5'd0 && r1 == last) fresh++;
            drive($urandom_range(3) != 0, 5'($urandom), $urandom, r1, 5'($urandom));
        end
        @(posedge clk);
        if (errors == 0 && compared >= 40000 && fresh > 1000)
            $display("PASS  比较了 %0d 个读出值，两个版本每一拍都相同；其中 %0d 次读的是上一拍刚写的寄存器", compared, fresh);
        else begin
            $display("FAIL  比较了 %0d 个读出值，%0d 拍不一样", compared, errors);
            $fatal(1);
        end
        $finish(0);
    end
endmodule
