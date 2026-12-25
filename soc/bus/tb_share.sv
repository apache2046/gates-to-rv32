// 量一量：两个主设备，各自去读自己的那块 RAM（第一拍要等 4 个周期），每次 8 个字，各读 50 次。
//   平时：crossbar，两边可以同时进行        P="-Ptb_share.SHARED=1"：两个主设备先合到一条总线上，再分给两块 RAM
`timescale 1ns/1ps
module tb_share #(
    parameter bit SHARED = 1'b0
);
    localparam int N = 50, BEATS = 8;
    logic clk = 1'b0, rst = 1'b1;
    always #5 clk = ~clk;

    mbus_pkg::req_t [1:0] m_req, s_req;
    mbus_pkg::rsp_t [1:0] m_rsp, s_rsp;
    mbus_master #(.NAME("m0"), .SEED(1)) m0 (.clk, .rst, .req(m_req[0]), .rsp(m_rsp[0]));
    mbus_master #(.NAME("m1"), .SEED(2)) m1 (.clk, .rst, .req(m_req[1]), .rsp(m_rsp[1]));
    mbus_ram #(.WORDS(1024), .LATENCY(4)) s0 (.clk, .rst, .req(s_req[0]), .rsp(s_rsp[0]));
    mbus_ram #(.WORDS(1024), .LATENCY(4)) s1 (.clk, .rst, .req(s_req[1]), .rsp(s_rsp[1]));

    if (SHARED) begin : g_bus
        mbus_pkg::req_t bus_req;
        mbus_pkg::rsp_t bus_rsp;
        mbus_xbar #(.NM(2), .NS(1), .BASE(32'd0), .MASK(32'd0)) join_ (.clk, .rst, .m_req(m_req), .m_rsp(m_rsp), .s_req(bus_req), .s_rsp(bus_rsp));
        mbus_xbar #(.NM(1), .NS(2)) split (.clk, .rst, .m_req(bus_req), .m_rsp(bus_rsp), .s_req(s_req), .s_rsp(s_rsp));
    end else begin : g_xbar
        mbus_xbar #(.NM(2), .NS(2)) xbar (.clk, .rst, .m_req(m_req), .m_rsp(m_rsp), .s_req(s_req), .s_rsp(s_rsp));
    end

    int cyc = 0;
    always @(posedge clk) cyc <= rst ? 0 : cyc + 1;

    initial begin
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        fork
            repeat (N) m0.read(32'h0000_0000, BEATS);
            repeat (N) m1.read(32'h1000_0000, BEATS);
        join
        if (SHARED) $display("一条总线：%0d 个字用了 %0d 个周期", 2 * N * BEATS, cyc);
        else        $display("crossbar：%0d 个字用了 %0d 个周期", 2 * N * BEATS, cyc);
        $finish;
    end
endmodule
