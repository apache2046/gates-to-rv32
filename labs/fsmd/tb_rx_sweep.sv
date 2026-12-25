// 发送方的速率从偏慢扫到偏快，每一档发一批随机字节，数一数收错几个。由 rxsweep.py 编译和运行。
// 帧与帧之间空出一段随机的时间，所以每一帧的起始位都落在接收方时钟的不同位置上。
//   +from=-80 +to=80 +step=5    速率偏差，千分之几（正数是发送方偏快）
//   +n=40                       每一档发多少个字节
`timescale 1ns/1ps
module tb_rx_sweep;
    parameter int CPB = 104;

    logic       clk = 1'b0, rst = 1'b1, line = 1'b1;
    logic       valid, frame_err, overrun, got;
    logic [7:0] data, sent, seen;
    int         from = -80, to = 80, step = 5, n = 40, wrong;
    real        len;

    uart_rx #(.CLKS_PER_BIT(CPB)) dut (.clk, .rst, .rx(line), .valid, .data, .ready(1'b1), .frame_err, .overrun);

    always #5 clk = ~clk;
    always @(posedge clk) if (valid) begin
        got  = 1'b1;
        seen = data;
    end

    initial begin
        void'($value$plusargs("from=%d", from));
        void'($value$plusargs("to=%d", to));
        void'($value$plusargs("step=%d", step));
        void'($value$plusargs("n=%d", n));
        repeat (3) @(negedge clk);
        rst = 1'b0;
        #(20.0 * CPB);
        for (int e = from; e <= to; e += step) begin
            len   = 10.0 * CPB / (1.0 + e / 1000.0);
            wrong = 0;
            for (int k = 0; k < n; k++) begin
                sent = 8'($urandom);
                got  = 1'b0;
                line = 1'b0; #(len);
                for (int i = 0; i < 8; i++) begin
                    line = sent[i]; #(len);
                end
                line = 1'b1; #(len);
                #(10.0 * CPB * (1.0 + $urandom_range(0, 999) / 1000.0));
                if (!got || seen != sent) wrong++;
            end
            $display("%0d %0d %0d", e, wrong, n);
        end
        $finish;
    end
endmodule
