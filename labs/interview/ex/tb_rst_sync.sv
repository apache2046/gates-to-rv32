// rst_sync 的测试台：在随机的时刻按下和松开复位引脚，其中有几次按下时时钟是停着的。
// 随机的时刻都带一个零头（0.3 或 0.5 ps），永远不会和时钟沿正好同时，结果就不取决于仿真器先算谁
`timescale 1ns/100fs
module tb_rst_sync;
    localparam real T = 10.0;            // 时钟周期（ns）

    logic clk = 1'b0, arst_n = 1'b1, rst;
    bit   run = 1'b1;                    // 0：时钟停住
    int   errors = 0, presses = 0;

    rst_sync dut (.*);

    always #(T / 2) if (run) clk = ~clk;

    task automatic bad(input string why);
        if (errors < 4) $display("  %0.4f ns：%s", $realtime, why);
        errors++;
    endtask

    // 每次松开之后数时钟上升沿。rst 变低必须正好在上升沿上，并且不早于第 2 个（只有一级触发器的，会早一个沿）
    realtime t_edge = -1;
    int      edges = 0;
    always @(posedge clk) begin
        t_edge = $realtime;
        edges++;
    end
    always @(posedge arst_n) edges = 0;
    always @(negedge rst) if (arst_n === 1'b1) begin
        if ($realtime != t_edge) bad("rst 变低的时刻不在时钟上升沿上");
        else if (edges < 2)      bad($sformatf("引脚松开后的第 %0d 个上升沿，rst 就变低了，应当等到第 2 个", edges));
    end

    initial begin
        $dumpfile("build/rst_sync.vcd");
        $dumpvars(0, tb_rst_sync);
        // 第一次按下在第 1 ns，第一个时钟沿还没有来
        #1 arst_n = 1'b0;
        #0.5 if (rst !== 1'b1) bad("arst_n 已经变低，rst 没有立刻变高（时钟一次都还没有跳过）");
        #30;
        for (int i = 0; i < 200; i++) begin
            // 松开。每 4 次里有 1 次特意放在时钟沿前后 30 ps 之内
            if (i % 4 == 0) @(posedge clk) #(9.970 + $urandom_range(59) / 1000.0 + 0.0003);
            else            #($urandom_range(9999) / 1000.0 + 0.0003);
            arst_n = 1'b1;
            repeat (3) @(posedge clk);
            #0.5 if (rst !== 1'b0) bad("引脚松开后过了 3 个上升沿，rst 还没有变低");
            repeat ($urandom_range(4)) @(posedge clk);
            // 按下。每 5 次里有 1 次先把时钟停掉
            if (i % 5 == 1) begin
                @(negedge clk);
                run = 1'b0;
            end
            #($urandom_range(9999) / 1000.0 + 0.0005);
            arst_n = 1'b0;
            presses++;
            #0.1 if (rst !== 1'b1) begin
                if (run) bad("arst_n 已经变低，rst 没有立刻变高");
                else     bad("arst_n 已经变低，rst 没有立刻变高（这时时钟停着，它不会自己变了）");
            end
            #25  if (rst !== 1'b1) bad("arst_n 还是低的，rst 却没有保持 1");
            run = 1'b1;
        end
        if (errors != 0) begin
            $display("FAIL  rst_sync：%0d 处不对", errors);
            $fatal(1);
        end
        $display("PASS  rst_sync：按下 %0d 次，每次都立刻复位、对着时钟沿松开", presses);
        $finish;
    end
endmodule
