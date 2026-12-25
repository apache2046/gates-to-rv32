// 练习 leanpipe 的测试台：随机的数据、随机的停顿，中途再复位一次。
// 模型是一个三格的队列。out_valid 每个周期都比；out_data 只在 out_valid 为 1 时比。
module tb_leanpipe;
    timeunit 1ns; timeprecision 1ps;

    logic        clk = 1'b0, rst = 1'b1, stall = 1'b0, in_valid = 1'b0;
    logic [31:0] in_data = '0;
    logic        out_valid;
    logic [31:0] out_data;
    logic        mv [3];
    logic [31:0] md [3];
    int          errors = 0, seen = 0, held = 0, n_seen, n_held;

    leanpipe dut (.*);
    always #5 clk = ~clk;

    task automatic step(input logic r);
        @(negedge clk);
        rst = r; stall = ($urandom_range(3) == 0); in_valid = ($urandom_range(2) != 0); in_data = $urandom;
        #1;
        if (rst) begin mv[0] = 1'b0; mv[1] = 1'b0; mv[2] = 1'b0; end          // 异步：不等时钟沿
        if (out_valid !== mv[2]) begin errors++; if (errors <= 3) $display("%0t：out_valid = %b，应为 %b", $time, out_valid, mv[2]); end
        @(posedge clk);
        if (!rst && !stall) begin
            md[2] = md[1]; md[1] = md[0]; md[0] = in_data;
            mv[2] = mv[1]; mv[1] = mv[0]; mv[0] = in_valid;
        end else if (!rst && mv[2]) held++;
        #1;
        if (out_valid !== mv[2]) begin errors++; if (errors <= 3) $display("%0t：out_valid = %b，应为 %b", $time, out_valid, mv[2]); end
        if (mv[2]) begin
            seen++;
            if (out_data !== md[2]) begin errors++; if (errors <= 3) $display("%0t：out_data = %h，应为 %h", $time, out_data, md[2]); end
        end
    endtask

    initial begin
        $timeformat(-9, 0, " ns", 0);
        mv[0] = 1'b0; mv[1] = 1'b0; mv[2] = 1'b0;
        repeat (3) step(1'b1);
        repeat (2000) step(1'b0);
        repeat (2) step(1'b1);
        repeat (2000) step(1'b0);
        n_seen = seen; n_held = held;
        repeat (30) begin                                     // 复位是异步的：rst 一来，out_valid 立刻变 0，不等时钟沿
            repeat (9) step(1'b0);
            step(1'b1);
        end
        if (errors == 0 && n_seen > 2000 && n_held > 400) $display("PASS  看了 %0d 个有效数据，其中停住等着的有 %0d 次", n_seen, n_held);
        else begin
            $display("FAIL  %0d 处不对（看了 %0d 个有效数据）", errors, seen);
            $fatal(1);
        end
        $finish(0);
    end
endmodule
