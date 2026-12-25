// 练习 uart_rx_par 的测试台：没有校验、奇校验、偶校验三份依次测。发送的一方有时故意翻转一位，有时把停止位弄歪。
`timescale 1ns/1ps
module rx_par_checker #(
    parameter int PARITY = 0
) (
    input  logic clk,
    input  logic go,
    output logic fin
);
    localparam int CPB = 16;

    logic       rst = 1'b1, line = 1'b1, valid, frame_err, par_err, overrun;
    logic [7:0] data, b, seen;
    logic       p, stop;
    int         got, perr, ferr, flip, want_got, want_perr, want_ferr;
    real        len;
    string      names [3] = '{"没有校验", "奇校验", "偶校验"};
    string      story;

    uart_rx_par #(.CLKS_PER_BIT(CPB), .PARITY(PARITY)) dut (
        .clk, .rst, .rx(line), .valid, .data, .ready(1'b1), .frame_err, .par_err, .overrun);

    always @(posedge clk) begin
        if (valid) begin
            got++;
            seen = data;
        end
        if (par_err)   perr++;
        if (frame_err) ferr++;
    end

    task automatic hold(input logic v);
        line = v;
        #(len);
    endtask

    initial begin
        fin = 1'b0;
        wait (go);
        repeat (3) @(negedge clk);
        rst = 1'b0;
        #(30.0 * CPB);
        for (int k = 0; k < 120; k++) begin
            got  = 0; perr = 0; ferr = 0;
            b    = 8'($urandom);
            len  = 10.0 * CPB * (0.98 + $urandom_range(0, 40) / 1000.0);
            flip = (k >= 4 && $urandom_range(0, 2) == 0) ? $urandom_range(0, (PARITY == 0) ? 7 : 8) : -1;    // 翻转哪一位
            stop = !(k >= 4 && $urandom_range(0, 9) == 0);
            p    = (PARITY == 1) ? !(^b) : ^b;
            hold(1'b0);
            for (int i = 0; i < 8; i++) hold(b[i] ^ (i == flip));
            if (PARITY != 0) hold(p ^ (flip == 8));
            hold(stop);
            line = 1'b1;
            #(15.0 * CPB * (1.0 + $urandom_range(0, 100) / 100.0));
            want_ferr = int'(!stop);
            want_perr = int'(stop && PARITY != 0 && flip >= 0);
            want_got  = int'(stop && !(PARITY != 0 && flip >= 0));
            if (flip >= 0 && flip < 8) b[flip] = !b[flip];
            if (got != want_got || perr != want_perr || ferr != want_ferr || (want_got == 1 && seen !== b)) begin
                if (flip < 0) story = "校验位正确";
                else          story = "路上翻转了一位";
                if (!stop)    story = {story, "，停止位是 0"};
                $display("FAIL  uart_rx_par（%s）第 %0d 帧，数据 %h，%s：", names[PARITY], k + 1, b, story);
                $display("      收到 %0d 个字节（最近一个是 %h），par_err %0d 次，frame_err %0d 次", got, seen, perr, ferr);
                $display("      应当是 %0d 个，%0d 次，%0d 次", want_got, want_perr, want_ferr);
                $fatal(1);
            end
        end
        fin = 1'b1;
    end
endmodule

module tb_uart_rx_par;
    logic clk = 1'b0, f0, f1, f2;

    always #5 clk = ~clk;

    rx_par_checker #(.PARITY(0)) u0 (.clk, .go(1'b1), .fin(f0));
    rx_par_checker #(.PARITY(1)) u1 (.clk, .go(f0),   .fin(f1));
    rx_par_checker #(.PARITY(2)) u2 (.clk, .go(f1),   .fin(f2));

    initial begin
        $dumpfile("build/uart_rx_par.vcd");
        $dumpvars(0, tb_uart_rx_par);
        wait (f2);
        $display("PASS  uart_rx_par：没有校验、奇校验、偶校验各 120 帧，全对");
        $finish;
    end
endmodule
