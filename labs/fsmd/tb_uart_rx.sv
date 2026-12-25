// 串口接收器的测试台：把上一章的发送器接在前面，发 "RV32!"，看能不能原样收回来。
// 接着在线上做三件坏事：一个窄毛刺、一个歪掉的停止位、把线一直拉低。
`timescale 1ns/1ps
module tb_uart_rx;
    localparam int CPB    = 16;
    localparam int BIT_NS = 10 * CPB;

    logic       clk = 1'b0, rst = 1'b1;
    logic       tx_valid = 1'b0, tx_ready, tx;
    logic [7:0] tx_data = 8'd0;
    logic       pull = 1'b1;                    // 测试台自己也能把线拉低
    logic       rx, valid, frame_err, overrun;
    logic [7:0] data;
    string      text = "RV32!", heard = "";
    int         errs = 0;

    assign rx = tx && pull;

    uart_tx #(.CLKS_PER_BIT(CPB)) u_tx (.clk, .rst, .valid(tx_valid), .data(tx_data), .ready(tx_ready), .tx);
    uart_rx #(.CLKS_PER_BIT(CPB)) dut  (.clk, .rst, .rx, .valid, .data, .ready(1'b1), .frame_err, .overrun);

    always #5 clk = ~clk;

    // 收到的字节一个一个记下来
    always @(posedge clk) begin
        if (!rst && valid) heard = {heard, string'(data)};
        if (!rst && frame_err) errs++;
    end

    task automatic send(input logic [7:0] b);
        @(negedge clk);
        tx_valid = 1'b1; tx_data = b;
        @(posedge clk);
        while (!tx_ready) @(posedge clk);
        @(negedge clk) tx_valid = 1'b0;
    endtask

    task automatic check(input string what, input string want, input int want_errs);
        $display("%s：收到 \"%s\"，帧错误 %0d 次", what, heard, errs);
        if (heard != want || errs != want_errs) begin
            $display("FAIL  uart_rx：应当收到 \"%s\"，帧错误 %0d 次", want, want_errs);
            $fatal(1);
        end
        heard = ""; errs = 0;
    endtask

    initial begin
        $dumpfile("build/uart_rx.vcd");
        $dumpvars(0, tb_uart_rx);
        repeat (3) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        #(BIT_NS);
        for (int i = 0; i < text.len(); i++) send(text[i]);
        #(12 * BIT_NS);
        check("正常发送", "RV32!", 0);

        #3 pull = 1'b0; #(BIT_NS / 4) pull = 1'b1;          // 四分之一位宽的毛刺，还不到采样的时刻
        #(12 * BIT_NS);
        check("一个毛刺", "", 0);

        fork                                                // 停止位的位置上被拉低
            send("A");
            begin @(negedge tx); #(9 * BIT_NS) pull = 1'b0; #(BIT_NS) pull = 1'b1; end
        join
        #(BIT_NS);
        send("B");
        #(12 * BIT_NS);
        check("停止位歪掉", "B", 1);

        pull = 1'b0; #(35 * BIT_NS) pull = 1'b1;            // 一直拉低三帧半的时间
        #(2 * BIT_NS);
        send("C");
        #(12 * BIT_NS);
        check("线一直低着", "C", 1);

        $display("PASS  uart_rx");
        $finish;
    end
endmodule
