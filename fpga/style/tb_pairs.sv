// 表里成对出现的写法，功能到底一不一样：同样的输入一起跑，逐个周期比。
`timescale 1ns/1ps
module tb_pairs;
    logic        clk = 1'b0, rst = 1'b1;
    logic [7:0]  d = 8'd0, q_ff, q_ring;
    logic [15:0] a = 16'd0;
    logic [19:0] y_mul, y_add;
    logic        we = 1'b0;
    logic [9:0]  wa = 10'd0, ra = 10'd0;
    logic [31:0] wd = 32'd0, r_old, r_x, r_norw;
    logic [7:0]  t_comb, t_sync, t_block, t_was;
    int          hits = 0;

    delay_ff   u0 (.clk, .d, .q(q_ff));
    delay_ring u1 (.clk, .rst, .d, .q(q_ring));
    mul10      u2 (.a, .y(y_mul));
    mul10_add  u3 (.a, .y(y_add));
    ram_old    u4 (.clk, .we, .waddr(wa), .raddr(ra), .wdata(wd), .rdata(r_old));
    ram_x      u5 (.clk, .we, .waddr(wa), .raddr(ra), .wdata(wd), .rdata(r_x));
    ram_norw   u6 (.clk, .we, .waddr(wa), .raddr(ra), .wdata(wd), .rdata(r_norw));
    rom_comb   u7 (.a(ra[7:0]), .d(t_comb));
    rom_sync   u8 (.clk, .a(ra[7:0]), .d(t_sync));
    rom_block  u9 (.clk, .a(ra[7:0]), .d(t_block));

    always #5 clk = ~clk;

    task automatic want(input logic ok, input string what);
        if (!ok) begin
            $display("FAIL  pairs：%0t ps，%s", $time, what);
            $fatal(1);
        end
    endtask

    initial begin
        // 先把 RAM 写满，免得读到没有写过的单元
        for (int i = 0; i < 1024; i++) begin
            @(negedge clk);
            rst = (i < 3);
            {we, wa, wd, d, a} = {1'b1, 10'(i), $urandom, 8'($urandom), 16'($urandom)};
        end
        for (int i = 0; i < 20000; i++) begin
            @(negedge clk);
            {we, wa, wd, d, a} = {1'($urandom), 10'($urandom), $urandom, 8'($urandom), 16'($urandom)};
            ra    = ($urandom_range(7) == 0) ? wa : 10'($urandom);          // 有意让一部分读写撞在一起
            t_was = 8'd0;
            #1 t_was = t_comb;
            @(posedge clk);
            #1;
            want(q_ff === q_ring, "两条延迟线不一样");
            want(y_mul === y_add, "乘以 10 的两种写法不一样");
            want(t_sync === t_was && t_block === t_was, "同步读的 ROM 应当晚一个周期给出同样的数");
            if (we && wa == ra) hits++;
            else want(r_old === r_x && r_old === r_norw, "三种 RAM 在没有撞上的时候也不一样");
        end
        $display("PASS  pairs：20000 个周期，成对的写法处处相同；读写撞在一起 %0d 次，那时只比前两样", hits);
        $finish;
    end
endmodule
