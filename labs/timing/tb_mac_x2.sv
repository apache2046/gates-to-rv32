// 两份并排的乘加：每个周期送进 0 到 2 组，两路各自排队核对
`timescale 1ns/1ps
module tb_mac_x2;
    logic        clk = 1'b0, rst = 1'b1;
    logic [1:0]  in_valid = '0, out_valid;
    logic [31:0] a = '0, b = '0;
    logic [63:0] c = '0, y;

    mac_x2 dut (.clk(clk), .rst(rst), .in_valid(in_valid), .a(a), .b(b), .c(c), .out_valid(out_valid), .y(y));

    always #5 clk = ~clk;

    logic [31:0] want0 [$], want1 [$];
    int          when0 [$];                       // 第 0 路的每一组是在第几个沿之前送进去的
    int          got = 0, bad = 0, edges = 0, latency = 0;

    always @(posedge clk) begin
        edges++;
        #1;
        if (!rst && out_valid[0]) begin
            if (want0.size() == 0 || y[31:0] !== want0[0]) bad++;
            latency = edges - when0[0];
            void'(want0.pop_front());
            void'(when0.pop_front());
            got++;
        end
        if (!rst && out_valid[1]) begin
            if (want1.size() == 0 || y[63:32] !== want1[0]) bad++;
            void'(want1.pop_front());
            got++;
        end
    end

    initial begin
        repeat (2) @(negedge clk);
        rst = 1'b0;
        repeat (2000) begin
            in_valid = 2'($urandom);
            a = $urandom; b = $urandom; c = {$urandom, $urandom};
            if (in_valid[0]) begin
                want0.push_back(32'(a[15:0]) * 32'(b[15:0]) + c[31:0]);
                when0.push_back(edges);
            end
            if (in_valid[1]) want1.push_back(32'(a[31:16]) * 32'(b[31:16]) + c[63:32]);
            @(negedge clk);
        end
        in_valid = '0;
        repeat (4) @(negedge clk);
        if (bad != 0 || want0.size() != 0 || want1.size() != 0) begin
            $display("FAIL  mac_x2：%0d 个结果不对，还有 %0d 个没有出来", bad, want0.size() + want1.size());
            $fatal(1);
        end
        $display("PASS  mac_x2：2000 个周期，两路一共出来 %0d 个结果，latency %0d 个周期", got, latency);
        $finish;
    end
endmodule
