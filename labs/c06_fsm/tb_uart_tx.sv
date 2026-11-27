`timescale 1ns/1ps
module tb_uart_tx;
    localparam int CPB    = 8;              // 仿真里让每一位只占 8 个时钟，波形短一些
    localparam int BIT_NS = CPB * 10;       // 时钟周期 10 ns → 每位 80 ns

    logic       clk = 1'b0;
    logic       rst, valid, ready, tx;
    logic [7:0] data;
    string      msg = "RV32!";
    string      got = "";

    uart_tx #(.CLKS_PER_BIT(CPB)) dut (.*);

    always #5 clk = ~clk;

    // ── 发送方：按握手规则把一个字节交给被测电路 ──
    task automatic send(input logic [7:0] b);
        @(negedge clk);
        valid = 1'b1; data = b;
        do @(posedge clk); while (!ready);      // 等到 valid 与 ready 同为 1 的那个沿
        @(negedge clk) valid = 1'b0;
    endtask

    // ── 接收方：像真正的串口接收器那样，只看 tx 这一根线 ──
    task automatic recv(output logic [7:0] b);
        @(negedge tx);                          // 起始位的下降沿
        #(BIT_NS / 2);
        if (tx !== 1'b0) $fatal(1, "起始位中点不是 0");
        for (int i = 0; i < 8; i++) begin
            #(BIT_NS) b[i] = tx;                // 每一位的正中间采样，低位在先
        end
        #(BIT_NS);
        if (tx !== 1'b1) $fatal(1, "停止位不是 1");
    endtask

    initial begin
        $dumpfile("build/uart_tx.vcd");
        $dumpvars(0, tb_uart_tx);
        rst = 1'b1; valid = 1'b0; data = 8'h00;
        repeat (3) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        fork
            for (int i = 0; i < msg.len(); i++) send(msg[i]);
            for (int i = 0; i < msg.len(); i++) begin
                logic [7:0] b;
                recv(b);
                if (b !== msg[i]) $fatal(1, "第 %0d 个字节收到 0x%h，应为 0x%h", i, b, msg[i]);
                got = {got, string'(b)};
                $display("收到 0x%h  '%s'", b, string'(b));
            end
        join
        if (got != msg) $fatal(1, "收到 \"%s\"，应为 \"%s\"", got, msg);
        #(BIT_NS);
        if (tx !== 1'b1 || ready !== 1'b1) $fatal(1, "发完之后应当回到空闲");
        $display("PASS  uart_tx：从串行线上收回了 \"%s\"", got);
        $finish;
    end
endmodule
