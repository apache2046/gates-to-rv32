// mulcut 的测试台：S = 1 到 5 五种切法同时算，每个周期一组新的输入。S 段的结果应当隔 S + 1 个上升沿出来
`timescale 1ns/1ps
module tb_mulcut;
    logic        clk = 1'b0;
    logic [15:0] a = '0, b = '0;
    always #5 clk = ~clk;

    logic [31:0] want [7];
    int          n = 0;
    int          errors [6];
    always @(posedge clk) begin                    // 在沿前一刻记下这个周期送进去的积
        for (int i = 6; i > 0; i--) want[i] <= want[i-1];
        want[0] <= 32'(a) * 32'(b);
        n <= n + 1;
    end

    for (genvar s = 1; s <= 5; s++) begin : g_s
        logic [31:0] p;
        mulcut #(.S(s)) u (.clk(clk), .a(a), .b(b), .p(p));
        always @(negedge clk) if (n > 8 && p !== want[s]) errors[s]++;
    end

    int total = 0;
    initial begin
        for (int s = 0; s < 6; s++) errors[s] = 0;
        repeat (3000) begin
            @(posedge clk); #2;
            a = 16'($urandom); b = 16'($urandom);
            if ($urandom % 16 == 0) a = 16'hFFFF;
            if ($urandom % 16 == 0) b = 16'hFFFF;
        end
        for (int s = 1; s <= 5; s++) begin
            if (errors[s] != 0) $display("  S = %0d：%0d 个周期不对", s, errors[s]);
            total += errors[s];
        end
        if (total != 0) begin
            $display("FAIL  mulcut");
            $fatal(1);
        end
        $display("PASS  mulcut：切成 1 到 5 段都对，结果依次隔 2 到 6 个上升沿出来");
        $finish;
    end
endmodule
