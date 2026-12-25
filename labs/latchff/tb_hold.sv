// hold 的测试台：四份电路，时钟晚到 0、1、2、3 ns；每一份都用三种周期跑一遍，数一数右边采错几次
`timescale 1ns/1ps
module tb_hold;
    localparam logic [0:15] BITS = 16'b0110_1000_1110_0101;
    logic       clk = 0, d = 0;
    wire  [3:0] q1, q2;
    logic [3:0] was;                            // 沿到来之前左边那只的值：右边应当采到它
    int         flips [4], wrong [4], bad = 0;
    int         first [4];                      // 最短的周期下错了几次，用来和更长的周期比

    // 依次是晚到 0、1、2、3 ns 的四份
    hold #(.LATE(0)) u0 (.clk(clk), .d(d), .q1(q1[0]), .q2(q2[0]));
    hold #(.LATE(1)) u1 (.clk(clk), .d(d), .q1(q1[1]), .q2(q2[1]));
    hold #(.LATE(2)) u2 (.clk(clk), .d(d), .q1(q1[2]), .q2(q2[2]));
    hold #(.LATE(3)) u3 (.clk(clk), .d(d), .q1(q1[3]), .q2(q2[3]));

    always @(q2[0]) flips[0]++;
    always @(q2[1]) flips[1]++;
    always @(q2[2]) flips[2]++;
    always @(q2[3]) flips[3]++;

    task automatic run(input int T);
        for (int k = 0; k < 4; k++) wrong[k] = 0;
        for (int i = 0; i < 16; i++) begin
            d = BITS[i];
            #(T / 2);
            was = q1;
            for (int k = 0; k < 4; k++) flips[k] = 0;
            clk = 1; #(T / 2);
            for (int k = 0; k < 4; k++)
                if (i > 0 && (q2[k] !== was[k] || flips[k] > 1)) wrong[k]++;
            clk = 0;
        end
        $display("周期 %4d ns%10d%12d%12d%12d", T, wrong[0], wrong[1], wrong[2], wrong[3]);
    endtask

    initial begin
        $dumpfile("build/hold.vcd");
        $dumpvars(0, tb_hold);
        $display("时钟晚到          0 ns        1 ns        2 ns        3 ns");
        run(20);
        for (int k = 0; k < 4; k++) first[k] = wrong[k];
        run(200);
        run(2000);
        for (int k = 0; k < 4; k++)
            if ((first[k] == 0) != (wrong[k] == 0)) bad++;      // 周期放长 100 倍，对的应当还对，错的应当还错
        if (first[0] != 0 || first[3] == 0 || bad != 0) begin
            $display("FAIL  hold：时钟同时到就错了，或者放长周期改变了对错");
            $fatal(1);
        end
        $display("PASS  hold：时钟同时到就全对；晚得多了就采错，周期放长 100 倍也没有用");
        $finish;
    end
endmodule
