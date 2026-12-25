// 从位流读回来的电路（chip，由 icebox_vlog 写出），和原来的代码比：同样的输入，每个周期都要一样。
`timescale 1ns/1ps
module tb_back;
    logic       clk = 1'b0, y0, q0;
    wire        y1, q1;
    logic [3:0] in = 4'd0;
    int         bad = 0;

    lut_demo u_src  (.clk, .a(in[3]), .b(in[2]), .c(in[1]), .d(in[0]), .y(y0), .q(q0));
    chip     u_back (.clk, .a(in[3]), .b(in[2]), .c(in[1]), .d(in[0]), .y(y1), .q(q1));

    always #5 clk = ~clk;

    initial begin
        in = 4'b0000;                                   // a = 0 一个周期，q 就从 x 变成 0
        repeat (2) @(negedge clk);
        for (int i = 0; i < 4000; i++) begin
            in = (i < 16) ? 4'(i) : 4'($urandom);       // 16 种输入先各来一次
            @(posedge clk);
            #1;
            if (y0 !== y1 || q0 !== q1) bad++;
            @(negedge clk);
        end
        if (bad != 0) $display("FAIL  back：4000 个周期里有 %0d 个不一样", bad);
        else          $display("PASS  back：4000 个周期，从位流读回来的电路和源代码处处相同");
        $finish;
    end
endmodule
