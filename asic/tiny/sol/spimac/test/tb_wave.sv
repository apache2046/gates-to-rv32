// 只为画波形：送三条命令，80（清零）、01 03 FB（累加 3 × −5）、02（读回来）。make spi-wave
`timescale 1ns / 1ps
module tb_wave;
    logic       clk = 0, rst_n = 0;
    logic [7:0] uio_in = 8'b0000_0001;            // [0] CS_N  [1] MOSI  [3] SCK
    wire  [7:0] uo_out, uio_out, uio_oe;
    always #10 clk = !clk;

    tt_um_yourname_spimac dut (.ui_in (8'd0), .uo_out, .uio_in, .uio_out, .uio_oe, .ena (1'b1), .clk, .rst_n);

    logic cs_n, mosi, sck, miso;                  // 画图用的名字
    assign {sck, mosi, cs_n} = {uio_in[3], uio_in[1], uio_in[0]};
    assign miso = uio_oe[2] ? uio_out[2] : 1'bz;

    logic [7:0] sent = 0, got = 0;                // 主机正在送的字节；这个字节的 8 位里收到的
    task automatic start();
        uio_in[0] = 0;
        #100;
    endtask
    task automatic stop();
        #100 uio_in[0] = 1;
        #300;
    endtask
    task automatic send(input logic [7:0] b);
        sent = b;
        for (int i = 7; i >= 0; i--) begin
            uio_in[1] = b[i];
            #100 got = {got[6:0], miso};          // 上升沿：两边同时采样
            uio_in[3] = 1;
            #100 uio_in[3] = 0;                   // 下降沿：两边同时换下一位
        end
    endtask

    logic [23:0] sum;
    initial begin
        $dumpfile("build/spi.vcd");
        $dumpvars(0, tb_wave);
        #95 rst_n = 1;
        #100;
        start(); send(8'h80); stop();
        start(); send(8'h01); send(8'h03); send(8'hFB); stop();
        start(); send(8'h02);
        for (int k = 0; k < 3; k++) begin
            send(8'h00);
            sum = {sum[15:0], got};
        end
        stop();
        $display("读到 %h，就是 %0d", sum, $signed(sum));
        $display("%s", $signed(sum) == -15 ? "PASS" : "FAIL");
        $finish;
    end
endmodule
