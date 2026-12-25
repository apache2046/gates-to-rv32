// 参考答案：先写一个，再在同一个周期里又写又读，然后把剩下的读出来
`timescale 1ns/1ps
module cex2tb;
    logic       clk = 1'b0, rst = 1'b1;
    logic       in_valid = 1'b0, out_ready = 1'b0, in_ready, out_valid;
    logic [7:0] in_data = 8'h00, out_data;

    fifo #(.WIDTH(8), .DEPTH(4)) dut (.*);
    always #5 clk = ~clk;

    // 一个周期：在下降沿给出输入，上升沿被采样
    int cycles = 0;
    task automatic step(input logic v, input logic [7:0] d, input logic r);
        in_valid = v; in_data = d; out_ready = r;
        cycles++;
        @(negedge clk);
    endtask

    // scoreboard：写进去的记下来，读出来的和它比
    logic [7:0] model [$], want;
    int         errors = 0;
    always @(posedge clk) if (!rst) begin
        if (out_valid && out_ready) begin
            want = 'x;
            if (model.size() != 0) want = model.pop_front();
            if (out_data !== want) begin
                errors++;
                $display("%0t ns：读出 %h，应当是 %h", $time / 1000, out_data, want);
            end
        end
        if (in_valid && in_ready) model.push_back(in_data);
    end

    initial begin
        repeat (2) @(negedge clk);
        rst = 1'b0;
        step(1'b1, 8'h11, 1'b0);        // 写进第一个
        step(1'b1, 8'h22, 1'b1);        // 同一个周期：写进第二个，读走第一个
        step(1'b0, 8'h00, 1'b1);        // 读第二个：错误的版本还在给第一个

        if (errors == 0) $display("RESULT 没有发现错误，用了 %0d 个周期", cycles);
        else             $display("RESULT 发现错误，用了 %0d 个周期", cycles);
        $finish;
    end
endmodule
