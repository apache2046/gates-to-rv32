// 两只触发器首尾相接，中间几乎没有逻辑；B 的时钟比 A 的晚到 skew。
// 五种接法、三种时钟周期，看 B 能不能总是收到 A 上个周期的值。
// 加 +SKEW=1500 只跑一种接法，并录下波形
`timescale 1ps/1ps
module tb_hold;
    int         T = 10000, SKEW = 0, PATH = 0;     // 单位 ps
    logic       clk_a = 1'b0, clk_b = 1'b0;
    logic [7:0] din = 8'd0, qa, db, qb;

    always #(T / 2) clk_a = ~clk_a;
    always @(clk_a) clk_b <= #(SKEW) clk_a;        // B 的时钟晚到
    always @(qa)    db    <= #(PATH) qa;           // 两级之间的路

    real_ff #(.W(8), .TCQ(500), .TSU(500), .THD(200)) u_a (.clk(clk_a), .d(din), .q(qa));
    real_ff #(.W(8), .TCQ(500), .TSU(500), .THD(200)) u_b (.clk(clk_b), .d(db),  .q(qb));

    always @(negedge clk_a) din <= din + 8'd1;     // 每个周期送进一个新的数

    int n_bad = 0;
    task automatic try(input int period, input int skew, input int path, output string res);
        logic ok, want_ok;
        T = period; SKEW = skew; PATH = path;
        repeat (4) @(posedge clk_a);
        ok = 1'b1;
        repeat (16) begin
            @(posedge clk_a);
            #(T / 4);                              // 两只触发器都换完新值了
            if (qb !== qa - 8'd1) ok = 1'b0;
        end
        want_ok = (500 + path >= skew + 200);      // t_cq + 路上的延迟 ≥ skew + t_hold
        if (ok != want_ok) n_bad++;
        if (ok) res = "对"; else res = "错";
    endtask

    int    one;
    string r1, r2, r3;
    initial begin
        if ($value$plusargs("SKEW=%d", one)) begin
            $dumpfile("build/hold.vcd");
            $dumpvars(0, tb_hold);
            try(10000, one, 0, r1);
            $display("B 的时钟晚 %0d ps：%s", one, r1);
            $finish(0);
        end
        $display("  接法                               周期 10 ns   20 ns   100 ns");
        try(10000, 0,    0, r1);   try(20000, 0,    0, r2);   try(100000, 0,    0, r3);
        $display("  时钟同时到，直接相连                    %s        %s       %s", r1, r2, r3);
        try(10000, 300,  0, r1);   try(20000, 300,  0, r2);   try(100000, 300,  0, r3);
        $display("  B 的时钟晚 0.3 ns，直接相连             %s        %s       %s", r1, r2, r3);
        try(10000, 400,  0, r1);   try(20000, 400,  0, r2);   try(100000, 400,  0, r3);
        $display("  B 的时钟晚 0.4 ns，直接相连             %s        %s       %s", r1, r2, r3);
        try(10000, 1500, 0, r1);   try(20000, 1500, 0, r2);   try(100000, 1500, 0, r3);
        $display("  B 的时钟晚 1.5 ns，直接相连             %s        %s       %s", r1, r2, r3);
        try(10000, 400, 200, r1);  try(20000, 400, 200, r2);  try(100000, 400, 200, r3);
        $display("  B 的时钟晚 0.4 ns，中间垫 0.2 ns        %s        %s       %s", r1, r2, r3);
        if (n_bad != 0) begin
            $display("FAIL  hold：%0d 种情形和不等式对不上", n_bad);
            $fatal(1);
        end
        $display("PASS  hold：15 种情形都和不等式一致");
        $finish;
    end
endmodule
