// 手工搭的寄存器堆（门级网表，可以带布线以后的延迟）和 RTL 并排跑，每个周期末尾比较两个读口和全部存储位。
//   · we、waddr、wdata、raddr 在时钟升起以后 TCQ 才变，变的那一小段时间里还故意乱跳一次：真的触发器后面接着组合逻辑时就是这样
//   · 锁存器一共 992 位，每个周期末尾全部和 RTL 的寄存器比一遍：写错了别的字，当场就看得见，不用等到读它
//   · +skew=x：时钟比前面的触发器晚 x ns 才到网表。真的时钟树两头总有一点先后，看它经得起多少
//   · +alate=x：地址和使能比数据再晚 x ns 变，负数就是数据比地址晚。平时它们一起变，旧的那个字会被地址先关上，替时钟挡了一下；
//     查 hold 要把这层运气去掉。数据先到：看它会不会写进旧的字。地址先到，而且五位有先有后，中间 x ns 是个谁也没要的地址：看那个字会不会被开一条缝，存进旧的数据
// 宏：DUT 网表的顶层；BYP RTL 的 BYPASS 参数；STATE 由 rf_check.py 生成，把网表里每一位的存储点接出来
`timescale 1ns / 1ps
`ifndef VCD
`define VCD "rf.vcd"
`endif
module tb_rf;
    parameter int CYCLES = 20000;
    real   half = 2.0, tcq = 0.35, skew = 0.0, alate = 0.0;
    logic        clk = 1'b1, late = 1'b1;
    logic        we = 1'b0;
    logic [4:0]  waddr = '0, raddr1 = '0, raddr2 = '0;
    logic [31:0] wdata = '0;
    wire  [31:0] a1, a2, b1, b2;
    wire  [31:0] state [32];
    int          errors = 0, compared = 0, fresh = 0;
    logic        ready = 1'b0;

    regfile #(.BYPASS (`BYP)) u_rtl (.clk, .we, .waddr, .wdata, .raddr1, .rdata1 (a1), .raddr2, .rdata2 (a2));
    always @(clk) late <= #(skew) clk;
    `DUT dut (.clk (late), .we (we), .waddr (waddr), .wdata (wdata), .raddr1 (raddr1), .rdata1 (b1), .raddr2 (raddr2), .rdata2 (b2));
`include `STATE

    // 上升沿以后 tcq：先跳到一个错的值，再过 tcq/4 才是对的
    task automatic drive(input logic w, input logic [4:0] wa, input logic [31:0] d, input logic [4:0] r1, input logic [4:0] r2);
        logic [4:0] early;                                          // 先到的是哪几位
        @(posedge clk);
        #(tcq);
        if (alate < 0.0) begin
            early = 5'($urandom);
            waddr = (wa & early) | (waddr & ~early);
            if ($urandom_range(1) == 1) we = w;
            #(-alate) we = w; waddr = wa; raddr1 = r1; raddr2 = r2;
        end
        wdata = $urandom;
        if (alate == 0.0) begin we = $urandom_range(1) == 1; waddr = 5'($urandom); raddr1 = 5'($urandom); raddr2 = 5'($urandom); end
        #(tcq / 4.0) wdata = d;
        #(alate > 0.0 ? alate : 0.0) we = w; waddr = wa; raddr1 = r1; raddr2 = r2;
    endtask

    always begin #(half) clk = 1'b0; #(half) clk = 1'b1; end

    // 周期末尾，上升沿之前 1 ps
    task automatic look;
        logic [31:0] want;
        compared++;
        if (a1 !== b1 || a2 !== b2) begin
            errors++;
            if (errors <= 3) $display("%0t：x%0d 应当是 %h，读出 %h；x%0d 应当是 %h，读出 %h", $time, raddr1, a1, b1, raddr2, a2, b2);
        end
        for (int i = 1; i < 32; i++) begin
            // BYP 时锁存器在周期末尾已经是新值，RTL 的寄存器要到下一个沿才变
            want = (`BYP && we && waddr == 5'(i)) ? wdata : u_rtl.regs[i];
            if (state[i] !== want) begin
                errors++;
                if (errors <= 3) $display("%0t：x%0d 里存着 %h，应当是 %h（这个周期 we=%b waddr=%0d）", $time, i, state[i], want, we, waddr);
            end
        end
    endtask
    always @(negedge clk) if (ready) begin #(half - 0.001); look(); end

    initial begin
        if ($value$plusargs("half=%f", half)) ;
        if ($value$plusargs("tcq=%f", tcq)) ;
        if ($value$plusargs("skew=%f", skew)) ;
        if ($value$plusargs("alate=%f", alate)) ;
`ifdef SDF
        $sdf_annotate(`SDF, dut);
`endif
        if ($test$plusargs("vcd")) begin $dumpfile(`VCD); $dumpvars(1, tb_rf); $dumpvars(1, dut); end
        for (int i = 1; i < 32; i++) drive(1'b1, 5'(i), $urandom, 5'd0, 5'd0);
        drive(1'b0, 5'd0, 32'd0, 5'd0, 5'd0);
        drive(1'b0, 5'd0, 32'd0, 5'd0, 5'd0);
        ready = 1'b1;
        // 每个字写全 0、全 1、走步的 1，写完当拍和下一拍都读
        for (int i = 0; i < 32; i++) begin
            drive(1'b1, 5'(i), 32'h0000_0000, 5'(i), 5'(31 - i));
            drive(1'b1, 5'(i), 32'hffff_ffff, 5'(i), 5'(i));
            drive(1'b0, 5'(i), 32'h0000_0000, 5'(i), 5'(i));
            for (int b = 0; b < 32; b += 5) drive(1'b1, 5'(i), 32'h1 << ((b + i) % 32), 5'(i), 5'(i + 1));
        end
        for (int n = 0; n < CYCLES; n++) begin
            logic [4:0] wa, last;
            last = waddr;
            wa   = 5'($urandom);
            if (we && last != 0) fresh++;
            drive($urandom_range(3) != 0, wa, $urandom, $urandom_range(3) == 0 ? wa : $urandom_range(3) == 0 ? last : 5'($urandom), 5'($urandom));
        end
        @(posedge clk);
        if (errors == 0) $display("PASS  %0d 个周期：两个读口和 992 位存储每个周期末尾都和 RTL 相同", compared);
        else             $display("FAIL  %0d 个周期里有 %0d 处不同", compared, errors);
        $finish(0);
    end
endmodule
