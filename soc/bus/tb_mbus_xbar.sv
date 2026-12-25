// mbus_xbar 的测试台：3 个主设备、3 块快慢不同的 RAM，全部随机停顿，各自和账本核对；每个口都有人盯着规矩。
// 开头先安排一次“撞车”：两个主设备同时要同一块 RAM，第三个去另一块，波形就截这一段
`timescale 1ns/1ps
module tb_mbus_xbar;
    localparam int NM = 3, NS = 3;
    logic clk = 1'b0, rst = 1'b1;
    always #5 clk = ~clk;

    mbus_pkg::req_t [NM-1:0] m_req;
    mbus_pkg::rsp_t [NM-1:0] m_rsp;
    mbus_pkg::req_t [NS-1:0] s_req;
    mbus_pkg::rsp_t [NS-1:0] s_rsp;

    mbus_master #(.NAME("m0"), .SEED(11)) m0 (.clk, .rst, .req(m_req[0]), .rsp(m_rsp[0]));
    mbus_master #(.NAME("m1"), .SEED(22)) m1 (.clk, .rst, .req(m_req[1]), .rsp(m_rsp[1]));
    mbus_master #(.NAME("m2"), .SEED(33)) m2 (.clk, .rst, .req(m_req[2]), .rsp(m_rsp[2]));

    mbus_xbar #(
        .NM(NM), .NS(NS),
        .BASE({32'h2000_0000, 32'h1000_0000, 32'h0000_0000}),
        .MASK({32'hf000_0000, 32'hf000_0000, 32'hf000_0000})
    ) dut (.clk, .rst, .m_req(m_req), .m_rsp(m_rsp), .s_req(s_req), .s_rsp(s_rsp));

    // 从设备：三块 RAM，各自前面站着一个慢性子（开头那次撞车不拖延，波形好看些；加 +polite 就一直不拖延）
    logic lazy = 1'b0;
    mbus_pkg::req_t r0, r1, r2;
    mbus_pkg::rsp_t q0, q1, q2;
    mbus_lazy #(.SEED(1)) z0 (.clk, .rst, .on(lazy), .up_req(s_req[0]), .up_rsp(s_rsp[0]), .dn_req(r0), .dn_rsp(q0));
    mbus_lazy #(.SEED(2)) z1 (.clk, .rst, .on(lazy), .up_req(s_req[1]), .up_rsp(s_rsp[1]), .dn_req(r1), .dn_rsp(q1));
    mbus_lazy #(.SEED(3)) z2 (.clk, .rst, .on(lazy), .up_req(s_req[2]), .up_rsp(s_rsp[2]), .dn_req(r2), .dn_rsp(q2));
    mbus_ram #(.WORDS(1024), .LATENCY(1)) s0 (.clk, .rst, .req(r0), .rsp(q0));
    mbus_ram #(.WORDS(1024), .LATENCY(2)) s1 (.clk, .rst, .req(r1), .rsp(q1));
    mbus_ram #(.WORDS(1024), .LATENCY(5)) s2 (.clk, .rst, .req(r2), .rsp(q2));

    // 互连对主设备扮演从设备，对从设备扮演主设备，所以两边的口都要盯
    for (genvar m = 0; m < NM; m++) begin : g_wm
        mbus_watch #(.NAME(m == 0 ? "m0" : m == 1 ? "m1" : "m2")) w (.clk, .rst, .req(m_req[m]), .rsp(m_rsp[m]));
    end
    for (genvar s = 0; s < NS; s++) begin : g_ws
        mbus_watch #(.NAME(s == 0 ? "s0" : s == 1 ? "s1" : "s2")) w (.clk, .rst, .req(s_req[s]), .rsp(s_rsp[s]));
    end

    // 波形里要看的几根线
    logic       s0_a_valid, s0_r_valid, s1_a_valid, s1_r_valid;
    logic [2:0] s0_owner, s1_owner;
    assign s0_a_valid = s_req[0].a_valid;
    assign s0_r_valid = s_rsp[0].r_valid;
    assign s1_a_valid = s_req[1].a_valid;
    assign s1_r_valid = s_rsp[1].r_valid;
    assign s0_owner   = dut.owner[0];
    assign s1_owner   = dut.owner[1];

    // 同一时刻有几个从口在忙：数一数并行到底发生了没有
    int both = 0;
    always @(posedge clk) if (!rst && $countones({dut.held[2] != 0, dut.held[1] != 0, dut.held[0] != 0}) >= 2) both++;

    int n = 300;
    initial begin
        void'($value$plusargs("n=%d", n));
        $dumpfile("build/mbus_xbar.vcd");
        $dumpvars(0, tb_mbus_xbar);
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        for (int i = 0; i < 4; i++) begin s0.mem[i] = 32'h0000_00a0 + i; s0.mem[8+i] = 32'h0000_00b0 + i; s1.mem[i] = 32'h0000_00c0 + i; end
        fork
            m0.read(32'h0000_0000, 4);
            m1.read(32'h0000_0020, 4);
            m2.read(32'h1000_0000, 4);
        join
        if (m0.rbuf[3] !== 32'ha3 || m1.rbuf[3] !== 32'hb3 || m2.rbuf[3] !== 32'hc3) $fatal(1, "FAIL  mbus_xbar：开头三次读的数据不对");
        repeat (4) @(posedge clk);
        if (!$test$plusargs("wave")) $dumpoff;         // 后面的随机部分很长，默认不记波形；要看就加 +wave
        lazy = !$test$plusargs("polite");

        // 每个主设备在每块 RAM 里各有 64 个字，互不重叠
        for (int k = 0; k < NS; k++) begin
            m0.win[k] = {4'(k), 28'h000};
            m1.win[k] = {4'(k), 28'h100};
            m2.win[k] = {4'(k), 28'h200};
        end
        m0.nwin = NS; m1.nwin = NS; m2.nwin = NS;
        m0.hole = 32'h7000_0000; m1.hole = 32'h3000_0040; m2.hole = 32'hffff_ffc0;
        m0.stall = 20; m1.stall = 40; m2.stall = 60;
        m0.messy = 1'b1; m1.messy = 1'b1; m2.messy = 1'b1;
        fork
            m0.traffic(n);
            m1.traffic(n);
            m2.traffic(n);
        join
        $display("PASS  mbus_xbar：3 个主设备共 %0d 次访问，全部和账本一致；有 %0d 个周期至少两个从设备同时在忙", m0.count + m1.count + m2.count, both);
        $finish;
    end

    initial begin
        #20_000_000;
        $fatal(1, "FAIL  mbus_xbar：等太久了，有一次访问没有走完");
    end
endmodule
