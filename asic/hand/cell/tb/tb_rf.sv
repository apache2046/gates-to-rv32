// 用自己的单元搭的寄存器堆（门级网表，可以带布线以后的延迟）和 RTL 并排跑，每个周期末尾比较两个读口。
//   · 输入在时钟升起以后 TCQ 才变，变之前先乱跳一次，像真的触发器后面接着组合逻辑那样
//   · 每次读到 x 都算错：两个字同时占一根位线、位线没有人驱动、D 和 DN 不是一对，都会在这里露出来
`timescale 1ns / 1ps
module tb_rf;
    parameter int CYCLES = 20000;
    real         half = 2.0, tcq = 0.35;
    logic        clk = 1'b1, we = 1'b0, ready = 1'b0;
    logic [4:0]  waddr = '0, raddr1 = '0, raddr2 = '0;
    logic [31:0] wdata = '0;
    wire  [31:0] a1, a2, b1, b2;
    int          errors = 0, compared = 0, fresh = 0;

    regfile #(.BYPASS (1'b1)) u_rtl (.clk, .we, .waddr, .wdata, .raddr1, .rdata1 (a1), .raddr2, .rdata2 (a2));
    rf_hand dut (.clk (clk), .we (we), .waddr (waddr), .wdata (wdata), .raddr1 (raddr1), .rdata1 (b1), .raddr2 (raddr2), .rdata2 (b2));

    task automatic drive(input logic w, input logic [4:0] wa, input logic [31:0] d, input logic [4:0] r1, input logic [4:0] r2);
        @(posedge clk);
        #(tcq) we = 1'($urandom); waddr = 5'($urandom); raddr1 = 5'($urandom); raddr2 = 5'($urandom); wdata = $urandom;
        #(tcq / 4.0) we = w; waddr = wa; wdata = d; raddr1 = r1; raddr2 = r2;
    endtask

    always begin #(half) clk = 1'b0; #(half) clk = 1'b1; end

    always @(negedge clk) if (ready) begin                          // 周期末尾，上升沿之前 1 ps
        #(half - 0.001);
        compared++;
        if (we && waddr != 0 && (waddr == raddr1 || waddr == raddr2)) fresh++;
        if (a1 !== b1 || a2 !== b2) begin
            errors++;
            if (errors <= 3) $display("%0t：x%0d 应当是 %h，读出 %h；x%0d 应当是 %h，读出 %h", $time, raddr1, a1, b1, raddr2, a2, b2);
        end
    end

    initial begin
        if ($value$plusargs("half=%f", half)) ;
        if ($value$plusargs("tcq=%f", tcq)) ;
`ifdef SDF
        $sdf_annotate(`SDF, dut);
`endif
        for (int i = 1; i < 32; i++) drive(1'b1, 5'(i), $urandom, 5'd0, 5'd0);
        drive(1'b0, 5'd0, 32'd0, 5'd0, 5'd0);
        drive(1'b0, 5'd0, 32'd0, 5'd0, 5'd0);
        ready = 1'b1;
        for (int i = 0; i < 32; i++) begin                          // 每个字写全 0、全 1、走步的 1，当拍和下一拍都读
            drive(1'b1, 5'(i), 32'h0000_0000, 5'(i), 5'(31 - i));
            for (int k = 0; k < 4; k++)                             // 两个口都盯着正在写的字，全 1、全 0 来回写：最慢的一条路，写 0 和写 1 都要走到
                drive(1'b1, 5'(i), k[0] ? 32'h0000_0000 : 32'hffff_ffff, 5'(i), 5'(i));
            drive(1'b1, 5'(i), 32'hffff_ffff, 5'(i), 5'(i));
            drive(1'b0, 5'(i), 32'h0000_0000, 5'(i), 5'(i));
            for (int b = 0; b < 32; b += 3) drive(1'b1, 5'(i), 32'h1 << ((b + i) % 32), 5'(i), 5'(i + 1));
        end
        for (int n = 0; n < CYCLES; n++)
            drive($urandom_range(3) != 0, 5'($urandom), $urandom, $urandom_range(3) == 0 ? waddr : 5'($urandom), 5'($urandom));
        for (int i = 0; i < 32; i++) drive(1'b0, 5'd0, 32'd0, 5'(i), 5'(31 - i));
        @(posedge clk);
        if (errors == 0) $display("PASS  %0d 个周期，两个读口每个周期末尾都和 RTL 相同，其中 %0d 次读的正是当拍在写的字", compared, fresh);
        else             $display("FAIL  %0d 个周期里有 %0d 个不同", compared, errors);
        $finish(0);
    end
endmodule
