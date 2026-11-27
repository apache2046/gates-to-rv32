// 同一个计数值，用两种编码各送一份到对面，看对面读到的是不是“发送端有过的值”。
//   make sim-bus_cross             普通仿真
//   make sim-bus_cross META=1      打开同步器的亚稳态模型
`timescale 1ns/1ps
module tb_bus_cross;
    localparam int W = 4;

    logic         clk_a = 1'b0, clk_b = 1'b0, rst_a = 1'b1, inc = 1'b0;
    logic [W-1:0] cnt_a, bin_b, gray_b;

    bus_cross #(.W(W), .GRAY(1'b0)) u_bin  (.clk_a, .rst_a, .inc, .cnt_a(cnt_a), .clk_b, .cnt_b(bin_b));
    bus_cross #(.W(W), .GRAY(1'b1)) u_gray (.clk_a, .rst_a, .inc, .cnt_a(),      .clk_b, .cnt_b(gray_b));

    always #5.0  clk_a = ~clk_a;         // 100 MHz
    always #3.65 clk_b = ~clk_b;         // 约 137 MHz，和 clk_a 没有整数关系

    // 发送端每 16 拍加一次 1：两次变化之间，对面有足够的时间看到稳定的值
    logic [W-1:0] prev_a = '0;
    int           tick   = 0;
    always @(posedge clk_a) begin
        tick <= tick + 1;
        inc  <= !rst_a && (tick % 16 == 15);
        if (inc) prev_a <= cnt_a;
    end

    // 接收端：每一拍读到的值，只可能是发送端现在的值，或者上一个值
    int samples = 0, bad_bin = 0, bad_gray = 0, shown = 0;
    bit ready   = 1'b0;
    always @(posedge clk_b) if (ready) begin
        samples++;
        if (bin_b !== cnt_a && bin_b !== prev_a) begin
            bad_bin++;
            if (shown < 4) begin
                shown++;
                $display("  二进制：发送端从 %0d（%b）变到 %0d（%b），接收端读到了 %0d（%b）",
                         prev_a, prev_a, cnt_a, cnt_a, bin_b, bin_b);
            end
        end
        if (gray_b !== cnt_a && gray_b !== prev_a) bad_gray++;
    end

    int  seed   = 1;
    real window = 1.0;              // 亚稳态模型的随机种子和窗口（ns），META=1 时才用得到
    bit  ok;
    initial begin
        void'($value$plusargs("seed=%d", seed));
        void'($value$plusargs("window=%f", window));
        ok = cdc_sim::setup(seed, window);
        if ($test$plusargs("wave")) begin
            $dumpfile("build/bus_cross.vcd");
            $dumpvars(0, tb_bus_cross);
        end
        repeat (4) @(posedge clk_a);
        @(negedge clk_a) rst_a = 1'b0;
        repeat (8) @(posedge clk_b);
        ready = 1'b1;
        repeat (16 * 400) @(posedge clk_a);         // 计数值变化 400 次
        $display("接收端读了 %0d 次。读到“发送端从来没有过的值”：二进制 %0d 次，Gray 码 %0d 次", samples, bad_bin, bad_gray);
        if (bad_gray != 0) $fatal(1, "tb_bus_cross：Gray 码也读错了");
        $display("PASS  tb_bus_cross");
        $finish;
    end
endmodule
