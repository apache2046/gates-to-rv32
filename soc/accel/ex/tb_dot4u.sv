// 练习 dot4u 的测试台：四条指令随机地混着来，每条都和测试台自己算的比；funct3 是 4 – 7、funct7 不是 0 的必须报 bad
`timescale 1ns/1ps
module tb_dot4u;
    logic        clk = 1'b0, rst = 1'b1, start = 1'b0, done, bad;
    logic [2:0]  funct3 = 3'd0;
    logic [6:0]  funct7 = 7'd0;
    logic [31:0] rs1 = 32'd0, rs2 = 32'd0, result, acc = 32'd0, want;
    int          seed = 5, sum;
    always #5 clk = ~clk;
    custom_unit dut (.*);

    function automatic logic [31:0] pick();                            // 多数随机，少数取边界
        int r;
        r = $unsigned($random(seed)) % 8;
        pick = r == 0 ? 32'h80808080 : r == 1 ? 32'h7f7f7f7f : r == 2 ? 32'hffffffff : $random(seed);
    endfunction

    initial begin
        repeat (2) @(negedge clk);
        rst = 1'b0;
        for (int t = 0; t < 20000; t++) begin
            rs1    = pick();
            rs2    = pick();
            funct3 = 3'($random(seed));
            funct7 = $unsigned($random(seed)) % 8 == 0 ? 7'($random(seed)) : 7'd0;
            start  = 1'b0;
            #1;
            if (bad !== (funct3 > 3'd3 || funct7 != 7'd0)) $fatal(1, "FAIL  dot4u：funct3 = %0d，funct7 = %0d 时 bad 是 %b", funct3, funct7, bad);
            if (!bad) begin
                sum = 0;
                for (int i = 0; i < 4; i++)
                    sum += (funct3 == 3'd3 ? int'(rs1[8*i +: 8]) : int'($signed(rs1[8*i +: 8]))) * int'($signed(rs2[8*i +: 8]));
                want  = funct3 == 3'd2 ? acc : funct3 == 3'd1 ? acc + sum : sum;
                start = 1'b1;
                #1;
                while (!done) @(negedge clk) start = 1'b0;             // 你的单元可以多用几个周期
                if (result !== want)
                    $fatal(1, "FAIL  dot4u：funct3 = %0d，rs1 = %h，rs2 = %h，应当是 %0d，得到 %0d", funct3, rs1, rs2, $signed(want), $signed(result));
                if (funct3 == 3'd1) acc = want;
                if (funct3 == 3'd2) acc = rs1;
            end
            @(negedge clk);
        end
        $display("PASS  dot4u");
        $finish;
    end
endmodule
