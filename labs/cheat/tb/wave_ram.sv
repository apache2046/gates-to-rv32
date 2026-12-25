// 给网页画波形用：三种 RAM 收到同一串输入，看同一拍读写同一地址时各读到什么
`timescale 1ns/1ps
module wave_ram;
    logic clk = 1'b0;
    always #5 clk = ~clk;
    logic       we = 1'b0;
    logic [8:0] addr = 9'd0;
    logic [7:0] wdata = 8'h00, rdata_rf, rdata_wf, rdata_nc;
    ram_rf u_rf (.clk, .we, .addr, .wdata, .rdata(rdata_rf));
    ram_wf u_wf (.clk, .we, .addr, .wdata, .rdata(rdata_wf));
    ram_nc u_nc (.clk, .we, .addr, .wdata, .rdata(rdata_nc));

    task automatic step(input logic w, input logic [8:0] ad, input logic [7:0] wd);
        we = w; addr = ad; wdata = wd;
        @(negedge clk);
    endtask

    initial begin
        // 先写两个地址，这一段不画
        step(1'b1, 9'd3, 8'hA1);
        step(1'b1, 9'd5, 8'h55);
        step(1'b0, 9'd5, 8'h00);
        $dumpfile("build/wave_ram.vcd");
        $dumpvars(0, wave_ram);
        step(1'b0, 9'd5, 8'h00);                // 读 5 号：55
        step(1'b1, 9'd3, 8'hB2);                // 写 3 号，同一拍也读 3 号：三种各不相同
        step(1'b0, 9'd3, 8'h00);                // 再读 3 号：三种都是 B2
        step(1'b0, 9'd5, 8'h00);
        $finish;
    end
endmodule
