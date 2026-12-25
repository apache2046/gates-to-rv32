// space 的测试台，亚稳态模型开着：写入端看到 in_space 够 4 个才开始一次连着 4 个的突发写，中途绝不应当被挡住。
`timescale 1ns/1ps
module tb_space;
    localparam int WIDTH = 8, DEPTH = 8, AW = 3;
    logic             wclk = 1'b0, rclk = 1'b0, wrst = 1'b1, rrst = 1'b1;
    logic             in_valid = 1'b0, in_ready, out_valid, out_ready = 1'b0;
    logic [WIDTH-1:0] in_data = '0, out_data;
    logic [AW:0]      in_space;

    space #(.WIDTH(WIDTH), .DEPTH(DEPTH)) dut (.*);

    always #5.0  wclk = ~wclk;
    always #6.1  rclk = ~rclk;

    logic [WIDTH-1:0] model [$];
    logic [WIDTH-1:0] want;
    int  over = 0, wrong = 0, blocked = 0, idle = 0, bursts = 0;
    bit  quiet = 1'b0;                              // 两边都停下来一段时间了：这时 in_space 应当正好
    always @(posedge wclk) if (!wrst) begin
        if (in_space > DEPTH - model.size()) begin
            over++;
            if (over <= 3) $display("  %0.1f ns：in_space = %0d，其实只剩 %0d 个空位", $realtime, in_space, DEPTH - model.size());
        end
        if (quiet && in_space !== (AW+1)'(DEPTH - model.size())) begin
            idle++;
            if (idle <= 3) $display("  %0.1f ns：已经安静了很久，in_space = %0d，空位其实有 %0d 个", $realtime, in_space, DEPTH - model.size());
        end
        if (in_valid && in_ready) model.push_back(in_data);
        if (in_valid && !in_ready) blocked++;
    end
    always @(posedge rclk) if (!rrst && out_valid && out_ready) begin
        want = model.pop_front();
        if (out_data !== want) wrong++;
    end

    int slow = 50;
    always @(negedge rclk) if (!rrst) out_ready = (cdc_sim::rnd() % 100 < slow);

    initial begin
        cdc_sim::init();
        repeat (6) @(posedge wclk);
        repeat (6) @(posedge rclk);
        @(negedge wclk) wrst = 1'b0;
        @(negedge rclk) rrst = 1'b0;
        for (int i = 0; i < 3000; i++) begin
            @(negedge wclk);
            if (in_space >= 4) begin
                bursts++;
                for (int k = 0; k < 4; k++) begin
                    in_valid = 1'b1;
                    in_data  = 8'(cdc_sim::rnd());
                    @(negedge wclk);
                end
                in_valid = 1'b0;
            end
            if (i % 100 == 99) begin                // 停一停：先让对面读走几个，再两边都不动
                slow = 0;
                repeat (12) @(posedge wclk);
                quiet = 1'b1;
                repeat (3) @(negedge wclk);
                quiet = 1'b0;
                slow  = 50;
            end
        end
        if (over + wrong + blocked + idle != 0 || bursts < 300) begin
            if (blocked != 0) $display("  突发写中途被挡住 %0d 次", blocked);
            if (wrong != 0)   $display("  读出来的数据错了 %0d 个", wrong);
            if (bursts < 300) $display("  3000 个周期里只开始了 %0d 次突发写：in_space 报得太少", bursts);
            $display("FAIL  space");
            $fatal(1, "in_space 不对");
        end
        $display("PASS  space：%0d 次突发写，一次也没有被挡住", bursts);
        $finish;
    end
endmodule
