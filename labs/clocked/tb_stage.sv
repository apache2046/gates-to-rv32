// stage 的测试台：有效的数据晚一个周期原样出来；任何时候 out_valid 都不许是 x；
// out_data 只在 out_valid 为 1 时检查，因为约定就是这样
`timescale 1ns/1ps
module tb_stage;
    logic       clk = 1'b0;
    logic       rst, in_valid, out_valid;
    logic [7:0] in_data, out_data;

    stage dut (.clk(clk), .rst(rst), .in_valid(in_valid), .in_data(in_data),
               .out_valid(out_valid), .out_data(out_data));

    always #5 clk = ~clk;

    task automatic step(input logic v, input logic [7:0] x);
        in_valid = v; in_data = x;
        @(posedge clk); #1;
        if (out_valid !== v || (v && out_data !== x)) begin
            $display("FAIL  stage：%0t ns，out_valid=%b out_data=%h，应当是 %b %h", $time, out_valid, out_data, v, x);
            $fatal(1, "有效的数据没有原样出来，或者标志不对");
        end
        @(negedge clk);
    endtask

    initial begin
        $timeformat(-9, 0, "", 0);
        $dumpfile("build/stage.vcd");
        $dumpvars(0, tb_stage);
        rst = 1'b1; in_valid = 1'b0; in_data = 8'h00;
        @(negedge clk); rst = 1'b0;
        step(1'b0, 8'h11);
        step(1'b0, 8'h22);
        step(1'b1, 8'hA5);
        step(1'b1, 8'h3C);
        step(1'b0, 8'h44);
        step(1'b1, 8'h7E);
        step(1'b0, 8'h55);
        $display("PASS  stage：有效的数据都原样出来了");
        $finish;
    end
endmodule
