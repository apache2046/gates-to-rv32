// uart_tx 的第一个测试台：一头按握手规则交字节，另一头只看 tx 这一根线，把字节读回来
`timescale 1ns/1ps
module tb_uart_tx;
    localparam int CPB    = 8;              // 仿真里每一位只占 8 个周期，波形短一些
    localparam int BIT_NS = CPB * 10;       // 时钟周期 10 ns，所以一位是 80 ns

    logic       clk = 1'b0;
    logic       rst, valid, ready, tx;
    logic [7:0] data;
    string      msg = "RV32!";
    string      got = "";

    uart_tx #(.CLKS_PER_BIT(CPB)) dut (.clk, .rst, .valid, .data, .ready, .tx);

    always #5 clk = ~clk;

    // 交一个字节：valid 拉高之后不撤，直到遇见一个 ready 也为 1 的上升沿
    task automatic send(input logic [7:0] b);
        @(negedge clk);
        valid = 1'b1; data = b;
        do @(posedge clk); while (!ready);
        @(negedge clk) valid = 1'b0;
    endtask

    // 收一个字节：和真的接收方一样，不看时钟、不看 valid，只看 tx
    task automatic recv(output logic [7:0] b);
        @(negedge tx);                          // 起始位的下降沿
        #(BIT_NS / 2);                          // 走到起始位的正中间
        if (tx !== 1'b0) $fatal(1, "FAIL  uart_tx：起始位的中点不是 0");
        for (int i = 0; i < 8; i++) begin
            #(BIT_NS) b[i] = tx;                // 每隔一位的时间看一眼，低位先到
        end
        #(BIT_NS);
        if (tx !== 1'b1) $fatal(1, "FAIL  uart_tx：停止位不是 1");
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
                if (b !== msg[i])
                    $fatal(1, "FAIL  uart_tx：第 %0d 个字节收到 0x%h，应当是 0x%h", i, b, msg[i]);
                got = {got, string'(b)};
                $display("收到 0x%h  '%s'", b, string'(b));
            end
        join
        #(BIT_NS);
        if (tx !== 1'b1 || ready !== 1'b1) $fatal(1, "FAIL  uart_tx：发完之后没有回到空闲");
        $display("PASS  uart_tx：从 tx 这一根线上收回了 \"%s\"", got);
        $finish;
    end

    // 看门狗：状态机写错了常常是卡住不动，recv 会一直等下去。到时间还没结束，就当作失败
    initial begin
        #(BIT_NS * 10 * 20);
        $fatal(1, "FAIL  uart_tx：等了 20 帧的时间还没有收完，状态机卡住了？");
    end
endmodule
