// 错误写法的后果：同样的输入喂给 bad/ 和 fixed/ 里的两份，打印各得到什么。
// 每行一种：名字|怎么试的|错的那份|改好的那份
`timescale 1ns/1ps
module tb_bad;
    logic clk = 1'b0;
    always #5 clk = ~clk;

    logic [7:0] a = 8'd0, b = 8'd0;
    logic       sel = 1'b0, en = 1'b0, load = 1'b0, rst = 1'b0;

    logic [7:0] avg0, avg1;
    avg_bad u_avg0 (.a, .b, .y(avg0));
    avg     u_avg1 (.a, .b, .y(avg1));

    logic signed [7:0] temp = 8'sd0;
    logic hot0, hot1;
    alarm_bad u_al0 (.temp, .limit(a), .hot(hot0));
    alarm     u_al1 (.temp, .limit(a), .hot(hot1));

    logic [7:0] sa0, sb0, sa1, sb1;
    swap_bad u_sw0 (.clk, .load, .x(a), .y(b), .a(sa0), .b(sb0));
    swap     u_sw1 (.clk, .load, .x(a), .y(b), .a(sa1), .b(sb1));

    logic [7:0] se0, se1, ho0, ho1, ty0, ty1, gq0, gq1, hd0, hd1;
    logic       hv0, hv1;
    sens_bad u_se0 (.sel, .a, .b, .y(se0));
    sens     u_se1 (.sel, .a, .b, .y(se1));
    hold_bad u_ho0 (.en, .d(a), .q(ho0));
    hold     u_ho1 (.en, .d(a), .q(ho1));
    typo_bad u_ty0 (.sel, .a, .b, .y(ty0));
    typo     u_ty1 (.sel, .a, .b, .y(ty1));
    gclk_bad u_gc0 (.clk, .en, .d(a), .q(gq0));
    gclk     u_gc1 (.clk, .en, .d(a), .q(gq1));
    halfrst_bad u_hr0 (.clk, .rst, .in_valid(1'b1), .in_data(a), .valid(hv0), .data(hd0));
    halfrst     u_hr1 (.clk, .rst, .in_valid(1'b1), .in_data(a), .valid(hv1), .data(hd1));

    initial begin
        a = 8'd200; b = 8'd100; #1;
        $display("avg|a = 200，b = 100，求平均|%0d|%0d", avg0, avg1);

        a = 8'd30; temp = -8'sd5; #1;
        $display("alarm|温度 −5，门限 30，超温了吗|%0d|%0d", hot0, hot1);

        @(negedge clk) load = 1'b1; a = 8'd1; b = 8'd2;
        @(negedge clk) load = 1'b0;
        @(negedge clk);
        $display("swap|装入 a = 1，b = 2，过一个时钟沿|a = %0d，b = %0d|a = %0d，b = %0d", sa0, sb0, sa1, sb1);

        sel = 1'b1; a = 8'd5; b = 8'd7; #1;
        b = 8'd9; #1;
        $display("sens|sel = 1，b 从 7 变成 9|y = %0d|y = %0d", se0, se1);

        en = 1'b1; a = 8'd3; #1;
        en = 1'b0; a = 8'd4; #1;
        $display("hold|en = 1 时 d = 3；然后 en = 0，d = 4|q = %0d|q = %0d", ho0, ho1);

        a = 8'd1; b = 8'd2; sel = 1'b1; #1;
        $display("typo|sel = 1，a = 1，b = 2|y = %b|y = %b", ty0, ty1);

        // en 在 clk 为高的时候抬起来：与门的输出跟着抬起来，凭空多出一个上升沿
        en = 1'b1; a = 8'h11;
        @(negedge clk) en = 1'b0; a = 8'h22;
        @(posedge clk) #2 en = 1'b1;
        #1 $display("gclk|en 在 clk 为高时变成 1，还没到下一个沿|q = %h|q = %h", gq0, gq1);
        en = 1'b0;

        @(negedge clk) rst = 1'b0; a = 8'h33;
        @(negedge clk) rst = 1'b1; a = 8'h44;
        @(negedge clk);
        $display("halfrst|复位期间 in_data 从 33 变成 44|data = %h|data = %h", hd0, hd1);
        $finish;
    end
endmodule
