// 整块 ULX3S：只碰板子上真的有的引脚。通电、PLL 锁定、引导程序、从串口装程序、按复位键
`timescale 1ns/1ps
module tb_ulx3s #(
    parameter ROM_INIT = ""
);
    logic       clk_25mhz = 1'b0, to_fpga, from_fpga, done, wifi_gpio0;
    logic [1:0] btn = 2'b01;                                // btn[0] 平时是 1，按下是 0
    logic [7:0] led;
    int         boots;
    always #20 clk_25mhz = ~clk_25mhz;
`ifdef NET                                                  // 综合出来的网表，参数已经化在里面
    ulx3s dut
`else
    ulx3s #(.SOC(1'b1), .ROM_INIT(ROM_INIT)) dut
`endif
        (.clk_25mhz, .ftdi_txd(to_fpga), .ftdi_rxd(from_fpga), .btn, .led, .wifi_gpio0);
    pc u_pc (.rx(from_fpga), .tx(to_fpga), .done);

    initial begin
        wait (done);
        if (wifi_gpio0 !== 1'b1) begin $display("\nFAIL  ulx3s：wifi_gpio0 应当一直是 1"); $fatal(1); end
        boots = u_pc.boots;
        btn[0] = 1'b0;                                      // 按住复位键一毫秒
        #1_000_000 btn[0] = 1'b1;
        wait (u_pc.boots == boots + 1);
        $display("\nPASS  ulx3s：从串口装进去的程序，输出一字不差；按一下复位，又回到引导程序");
        $finish;
    end
    initial begin
        #50_000_000;
        if (!u_pc.asked) begin $display("\nFAIL  ulx3s：50 毫秒过去了，电脑还没有看懂芯片说的话"); $fatal(1); end
        #1_000_000_000;
        begin $display("\nFAIL  ulx3s：一秒过去了，程序还没有说完"); $fatal(1); end
    end
endmodule
