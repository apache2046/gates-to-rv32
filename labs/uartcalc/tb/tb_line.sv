// 总验收的测试台：只有两根线。照着文件从 rx 送字节，把 tx 上收到的字节写进另一个文件。
// 它不知道什么是算式，对错由 accept.py 判断。
//   +ask=文件   每行两个数：做什么、做多少（十六进制）
//                 0 xx  送一个字节     1 xx  送一个停止位坏掉的字节     2 0  等到 tx 安静下来，记一个号     3 n  空着 n 位的时间
//   +got=文件   每行一个收到的字节（十六进制）；W 是记的号；E 是停止位不对
//   +fast=n     发送方的时钟快千分之 n，可以是负数
//   +vcd        把波形写到 build/try.vcd
`timescale 1ns/1ps
module tb_line;
    localparam int CPB = 8;                             // 一位 8 个周期
    localparam real NS = 10.0 * CPB;                    // 接收这一侧，一位多长

    logic  clk = 1'b0, rst = 1'b1, rx = 1'b1, tx;
    int    fin, fout, kind, value, n, fast = 0, quiet = 0;
    string ask, got;
    real   bit_ns;

    uartcalc #(.CLKS_PER_BIT(CPB)) dut (.clk, .rst, .rx, .tx);

    always #5 clk = ~clk;

    task automatic send(input logic [7:0] c, input logic stop);
        rx = 1'b0; #(bit_ns);
        for (int i = 0; i < 8; i++) begin
            rx = c[i]; #(bit_ns);
        end
        rx = stop; #(bit_ns);
        rx = 1'b1;
    endtask

    initial forever begin : listen
        logic [7:0] c;
        @(negedge tx);
        #(1.5 * NS);
        for (int i = 0; i < 8; i++) begin
            c[i] = tx; #(NS);
        end
        $fdisplay(fout, "%s%h", (tx === 1'b1) ? "" : "E", c);
    end

    always @(posedge clk) quiet <= (tx === 1'b1) ? quiet + 1 : 0;       // tx 已经安静了几个周期

    initial begin
        if (!$value$plusargs("ask=%s", ask) || !$value$plusargs("got=%s", got)) $fatal(1, "要写 +ask= 和 +got=");
        void'($value$plusargs("fast=%d", fast));
        if ($test$plusargs("vcd")) begin
            $dumpfile("build/try.vcd");
            $dumpvars(0, tb_line);
        end
        bit_ns = NS / (1.0 + real'(fast) / 1000.0);
        fin  = $fopen(ask, "r");
        fout = $fopen(got, "w");
        repeat (4) @(negedge clk);
        rst = 1'b0;
        #(4 * NS);
        forever begin
            n = $fscanf(fin, "%d %h", kind, value);
            if (n != 2) break;
            case (kind)
                0: send(value[7:0], 1'b1);
                1: send(value[7:0], 1'b0);
                2: begin
                    #(20 * NS);                                         // 回答要在两个字节的时间里开口
                    for (int t = 0; t < 40 * 10 * CPB && quiet < 12 * CPB; t++) @(negedge clk);
                    $fdisplay(fout, "W");
                end
                default: #(value * bit_ns);
            endcase
        end
        #(20 * NS);
        for (int t = 0; t < 400 * CPB && quiet < 24 * CPB; t++) @(negedge clk);
        $fclose(fout);
        $finish;
    end
endmodule
