// 公式说积压 60 个，真的异步 FIFO 要多深？100 MHz 连写 120 个，50 MHz 每个周期读一个。
// FIFO 用的是 ../cdc/afifo.sv，亚稳态模型打开。两个时钟的相位每次错开 0.5 ns，40 种正好转一圈，每种写 5 次。
// 换深度：make fifo DEPTH=32
`timescale 1ns/1ps
module tb_fifo_depth #(parameter int DEPTH = 64);
    localparam int N = 120, PHASES = 40, REPEAT = 5;

    logic                   wclk = 1'b0, wrst = 1'b1, in_valid = 1'b0, in_ready;
    logic                   rclk = 1'b0, rrst = 1'b1, out_valid;
    logic                   out_ready = 1'b1;               // 读的一边从来不停
    logic [7:0]             in_data = '0, out_data;
    logic [$clog2(DEPTH):0] out_count;
    int                     goal = 0, pushes = 0, pops = 0, peak = 0, stalls = 0, wrong = 0;
    real                    slip = 0.0;                     // 下一次 rclk 变低以后，多等这么久

    afifo #(.WIDTH(8), .DEPTH(DEPTH)) dut (.*);

    always #5 wclk = ~wclk;
    always begin
        #10 rclk = ~rclk;
        if (!rclk && slip != 0.0) begin
            #(slip);
            slip = 0.0;
        end
    end

    // 写：还没写够 goal 个，valid 就一直是 1。没有被接收时 pushes 不变，数据也就不变
    always @(negedge wclk) if (!wrst) begin
        in_valid = pushes < goal;
        in_data  = pushes[7:0];
    end
    always @(posedge wclk) if (!wrst && in_valid) begin
        if (in_ready) begin
            pushes++;
            if (pushes - pops > peak) peak = pushes - pops;
        end else begin
            stalls++;
        end
    end
    // 读：第几个字就应当是几
    always @(posedge rclk) if (!rrst && out_valid) begin
        if (out_data !== pops[7:0]) wrong++;
        pops++;
    end

    initial begin
        cdc_sim::init();
        repeat (6) @(posedge rclk);
        @(negedge wclk) wrst = 1'b0;
        @(negedge rclk) rrst = 1'b0;
        for (int p = 0; p < PHASES; p++) begin
            repeat (REPEAT) begin
                repeat (10) @(posedge rclk);                // 两次突发之间歇够，指针都追上了
                goal = goal + N;
                wait (pops == goal);
            end
            slip = 0.5;
        end
        $display("深度 %0d，%0d 种相位，每种写 %0d 次：最多同时存着 %0d 个，写入端一共停了 %0d 个周期", DEPTH, PHASES, REPEAT, peak, stalls);
        if (wrong == 0) $display("PASS  %0d 个字全部按次序读出来", pops);
        else            $display("FAIL  有 %0d 个字读出来不对", wrong);
        $finish;
    end
    initial begin
        #2_000_000;
        $display("FAIL  超时：写入 %0d 个，读出 %0d 个", pushes, pops);
        $finish;
    end
endmodule
