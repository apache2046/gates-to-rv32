// 练习 max8 的测试台：随机的数、随机的空档，每个周期都查 out_valid，为 1 时查 y
`timescale 1ns/1ps
module tb_max8;
    logic         clk = 1'b0, rst = 1'b1, in_valid = 1'b0, out_valid;
    logic [127:0] x = '0;
    logic [15:0]  mask = '0, y;
    max8 dut (.*);
    always #5 clk = ~clk;

    logic        v [3];                                 // 收下的那个沿算第一个，第三个沿之后出来
    logic [15:0] w [3];
    logic [15:0] best;
    int          bad = 0, seen = 0;

    initial begin
        for (int i = 0; i < 3; i++) begin
            v[i] = 1'b0;
            w[i] = '0;
        end
        repeat (3) @(negedge clk);
        rst = 1'b0;
        for (int n = 0; n < 3000; n++) begin
            in_valid = ($urandom % 4) != 0;
            for (int i = 0; i < 4; i++) x[32*i +: 32] = $urandom;
            if (n % 3 == 0) for (int i = 0; i < 8; i++) x[16*i +: 16] = 16'(16'hFFF0 + ($urandom % 8));     // 很接近的数
            mask = 16'($urandom);
            best = '0;
            for (int i = 0; i < 8; i++) if (x[16*i +: 16] > best) best = x[16*i +: 16];
            @(posedge clk);
            v[2] = v[1];  v[1] = v[0];  v[0] = in_valid;
            w[2] = w[1];  w[1] = w[0];  w[0] = best ^ mask;
            @(negedge clk);
            if (out_valid !== v[2] || (v[2] && y !== w[2])) begin
                bad++;
                if (bad <= 3) $display("第 %0d 个周期：out_valid = %b，y = %h；应当是 %b、%h", n, out_valid, y, v[2], w[2]);
            end
            seen += 32'(v[2]);
        end
        // 中途复位：流水线里装满了有效的数，复位一个周期，它们一个也不许再冒出来
        for (int n = 0; n < 8; n++) begin
            in_valid = 1'b1;
            repeat (4) @(negedge clk);
            rst = 1'b1;
            @(negedge clk);
            rst = 1'b0;
            in_valid = 1'b0;
            repeat (3) begin
                if (out_valid !== 1'b0) begin
                    bad++;
                    if (bad == 1) $display("复位之后 out_valid 还是 1：复位以前收下的数又冒了出来");
                end
                @(negedge clk);
            end
        end
        if (bad != 0) $fatal(1, "FAIL  max8：%0d 个周期不对", bad);
        $display("PASS  max8：%0d 组都对，出来的时刻也没有变", seen);
        $finish;
    end
endmodule
