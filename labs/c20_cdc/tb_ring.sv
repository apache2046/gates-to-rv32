// 在随机的时刻松开复位 200 次，每次之后看环形计数器还是不是“只有一位是 1”。
//   make sim-ring             普通仿真
//   make sim-ring META=1      打开“复位在时钟沿附近才松开”的模型
`timescale 1ns/1ps
module tb_ring;
    logic       clk = 1'b0, arst_n = 1'b0;
    logic [7:0] q_raw, q_sync;

    ring #(.SYNC(1'b0)) u_raw  (.clk, .arst_n, .q(q_raw));
    ring #(.SYNC(1'b1)) u_sync (.clk, .arst_n, .q(q_sync));

    always #5 clk = ~clk;

    logic rst_n;                                        // 复位同步器的输出，拿出来看波形
    assign rst_n = u_sync.rst_n;

    int unsigned rng = 32'h1F2E_3D4C;
    function automatic int unsigned rnd();
        rng ^= rng << 13;
        rng ^= rng >> 17;
        rng ^= rng << 5;
        return rng;
    endfunction

    int  seed = 1, n = 200, bad_raw = 0, bad_sync = 0;
    real window = 1.0;
    bit  ok;

    initial begin
        void'($value$plusargs("seed=%d", seed));
        void'($value$plusargs("window=%f", window));
        ok  = cdc_sim::setup(seed, window);
        rng = 32'h85EB_CA6B * (seed + 1);
        if ($test$plusargs("wave")) begin
            $dumpfile("build/ring.vcd");
            $dumpvars(0, tb_ring);
        end
        for (int i = 0; i < n; i++) begin
            arst_n = 1'b0;
            if (i == 0) #22.0;                          // 第一次固定在 22 ns 松开（两个时钟沿的正中间），方便看波形
            else        #(20.0 + 0.001 * (rnd() % 10000));  // 以后每次保持 20 到 30 ns，松开的时刻和时钟无关
            arst_n = 1'b1;
            repeat (20) @(posedge clk);
            #1;
            if ($countones(q_raw) != 1) begin
                bad_raw++;
                if (bad_raw <= 2) $display("  第 %0d 次：直接用异步复位的那个，20 拍之后 q = %b", i + 1, q_raw);
            end
            if ($countones(q_sync) != 1) bad_sync++;
        end
        $display("松开复位 %0d 次。环形计数器坏掉的次数：直接接复位 %0d 次，过复位同步器 %0d 次", n, bad_raw, bad_sync);
        if (bad_sync != 0) $fatal(1, "tb_ring：过了复位同步器还是坏了");
        $display("PASS  tb_ring");
        $finish;
    end
endmodule
