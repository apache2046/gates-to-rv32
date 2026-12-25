// 整个系统的测试台，RTL 和网表都用它：只看得见引脚，和真的板子一样。把串口送出来的字和预期的一个一个比。
`timescale 1ns/1ps
module tb_gate #(
    parameter     RAM_INIT  = "",                       // 这三个只有 RTL 才用；网表里它们早已定死了
    parameter int RAM_BYTES = 65536,
    parameter int BAUD      = 1_562_500
);
    logic       clk = 1'b0, tx;
    logic [7:0] led;
`ifdef RTL
    soc_fpga #(.CLK_HZ(25_000_000), .RAM_INIT(RAM_INIT), .RAM_BYTES(RAM_BYTES), .BAUD(BAUD))
`else
    soc_fpga
`endif
        dut (.clk, .locked(1'b1), .rst_btn(1'b0), .uart_rx(1'b1), .uart_tx(tx), .btn(8'd0), .led);
    always #20 clk = ~clk;                              // 25 MHz

    int unsigned cycles = 0;
    always @(posedge clk) cycles++;

    // 一个字符：起始位、8 个数据位（低位在前）、停止位，每位 16 个周期（仿真时把波特率设到最高）
    task automatic get(output logic [7:0] c);
        @(negedge tx);
        repeat (24) @(posedge clk);
        for (int i = 0; i < 8; i++) begin
            c[i] = tx;
            repeat (16) @(posedge clk);
        end
        if (tx !== 1'b1) $display("FAIL  gate：没有停止位");
    endtask

    string      name;
    int         file, want, n = 0;
    logic [7:0] c;
    logic       ok = 1'b1;
    initial begin
        if (!$value$plusargs("expect=%s", name)) name = "";
        file = $fopen(name, "r");
        if (file == 0) begin
            $display("FAIL  gate：打不开 %s", name);
            ok = 1'b0;
        end else begin
            want = $fgetc(file);
            while (ok && want >= 0) begin
                get(c);
                if (c === 8'(want)) begin
                    $write("%c", c);
                    n++;
                    want = $fgetc(file);
                end else if (c !== 8'h0d) begin         // 程序送回车加换行，文件里只有换行，所以回车不算错
                    $display("\nFAIL  gate：第 %0d 个字符应当是 %b，收到 %b", n + 1, 8'(want), c);
                    ok = 1'b0;
                end
            end
        end
        if (ok) $display("PASS  gate：%0d 个字符全对，一共 %0d 个周期", n, cycles);
        $finish;
    end
    initial begin
        #40_000_000;                                    // 一百万个周期还没有说完，就当它死了
        $display("FAIL  gate：超时，收到 %0d 个字符", n);
        $finish;
    end
endmodule
