// uart_tx_par 的测试台：三种校验方式各一份，逐个周期核对 tx 和 ready
`timescale 1ns/1ps
module par_checker #(
    parameter int CPB    = 8,
    parameter int PARITY = 0
) (
    input  logic clk,
    output logic fin,
    output logic err
);
    logic       rst = 1'b1, valid = 1'b0, ready, tx;
    logic [7:0] data = 8'h00;

    uart_tx_par #(.CLKS_PER_BIT(CPB), .PARITY(PARITY)) dut (.clk, .rst, .valid, .data, .ready, .tx);

    logic line [$];                         // 参考模型：从下一个周期起，tx 依次应当是什么
    logic took, want;
    int   sent = 0, gap = 0;

    function automatic void push_bit(input logic b);
        for (int k = 0; k < CPB; k++) line.push_back(b);
    endfunction

    task automatic expect_eq(input string name, input logic got, input logic w);
        if (got !== w && !err) begin
            $display("  PARITY=%0d，%0d ns，第 %0d 个字节（0x%h）：%s=%b，应当是 %b",
                     PARITY, $time, sent, data, name, got, w);
            err = 1'b1;
        end
    endtask

    initial begin
        fin = 1'b0; err = 1'b0; took = 1'b0;
        repeat (3) @(negedge clk);
        while (sent < 300 && !err) begin
            @(negedge clk);
            rst = 1'b0;
            if (gap > 0) begin
                valid = 1'b0;
                gap--;
            end else if (!valid || took) begin
                valid = 1'b1;
                data  = 8'($urandom);
            end
            #1;
            expect_eq("ready", ready, line.size() <= 1);
            took = valid && ready;
            @(posedge clk);
            if (line.size() > 0) void'(line.pop_front());
            if (took) begin
                push_bit(1'b0);
                for (int i = 0; i < 8; i++) push_bit(data[i]);
                if (PARITY == 1) push_bit($countones(data) % 2 == 0);       // 凑成奇数个 1
                if (PARITY == 2) push_bit($countones(data) % 2 == 1);       // 凑成偶数个 1
                push_bit(1'b1);
                sent++;
                gap = ($urandom_range(0, 2) == 0) ? $urandom_range(1, 14 * CPB) : 0;
            end
            #1;
            want = (line.size() == 0) ? 1'b1 : line[0];
            expect_eq("tx", tx, want);
        end
        fin = 1'b1;
    end
endmodule

module tb_uart_tx_par;
    logic       clk = 1'b0;
    logic [2:0] fin, err;

    always #5 clk = ~clk;

    par_checker #(.CPB(5), .PARITY(0)) u_none (.clk, .fin(fin[0]), .err(err[0]));
    par_checker #(.CPB(8), .PARITY(1)) u_odd  (.clk, .fin(fin[1]), .err(err[1]));
    par_checker #(.CPB(3), .PARITY(2)) u_even (.clk, .fin(fin[2]), .err(err[2]));

    initial begin
        $dumpfile("build/uart_tx_par.vcd");
        $dumpvars(0, u_odd);
        wait (&fin);
        if (err != 3'b000) begin
            $display("FAIL  uart_tx_par：PARITY = 0、1、2 里，不对的有 %0d 种", $countones(err));
            $fatal(1);
        end
        $display("PASS  uart_tx_par：三种校验方式各 300 个字节，每个周期都对");
        $finish;
    end
endmodule
