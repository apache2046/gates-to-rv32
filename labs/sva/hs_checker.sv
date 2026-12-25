// valid / ready 协议检查器：只看一个握手接口上的几根线，不认识任何具体的模块。
//
//   断言          规矩
//     a_hold      valid 举起来之后，没被收下就不许放下
//     a_stable    等待期间 data 不许变
//     a_reset     复位期间 valid 必须为 0，从第二个复位周期查起（第一个沿之前寄存器还没有值）
//     a_wait      一次传输最多等 MAX_WAIT 个周期；MAX_WAIT = 0 表示不限，不查
//     a_known     valid、ready 不许是 x，valid 为 1 时 data 也不许含 x（只在仿真里查）
//   覆盖          这些情形出现过没有
//     c_xfer      传成了一次
//     c_stall     等过至少一个周期才传成
//     c_b2b       连着两个周期各传成一次
//
// 用法：例化在测试台里，或者 bind 到设计上。
// 形式验证时，由求解器扮演的那一方要守的规矩改成假设：
//     SRC_ASSUME = 1    a_hold、a_stable、a_reset 改用 assume（查设计的输入端）
//     DST_ASSUME = 1    a_wait 改用 assume（查设计的输出端）
//
// 全部用“寄存器 + 时钟沿上的立即断言”写成，所以 Icarus、Verilator 和 Yosys 的两种前端都认。
module hs_checker #(
    parameter int WIDTH      = 8,
    parameter int MAX_WAIT   = 0,
    parameter bit SRC_ASSUME = 1'b0,
    parameter bit DST_ASSUME = 1'b0,
    parameter bit CHECK_X    = 1'b1
) (
    input logic             clk,
    input logic             rst,
    input logic             valid,
    input logic             ready,
    input logic [WIDTH-1:0] data
);
    localparam int CW = $clog2(MAX_WAIT + 2);

    // ── 记住上一个周期：断言自己不会回头看，要用的都得先存下来 ──
    logic             in_rst;               // 上一个周期在复位
    logic             stalled;              // 上一个周期 valid 为 1，却没有被收下
    logic             moved;                // 上一个周期传成了
    logic [CW-1:0]    waited;               // 这一次传输已经等了几个周期
    logic [WIDTH-1:0] held;                 // 上一个周期的 data

    initial begin                           // 第一个沿之前就要有确定的值，否则开头会误报
        in_rst  = 1'b0;
        stalled = 1'b0;
        moved   = 1'b0;
        waited  = '0;
    end

    always @(posedge clk) begin
        in_rst  <= rst;
        held    <= data;
        stalled <= !rst && valid && !ready;
        moved   <= !rst && valid && ready;
        if (rst || !valid || ready)       waited <= '0;
        else if (waited != CW'(MAX_WAIT)) waited <= waited + 1'b1;
    end

    // ── 发送方的规矩 ──
    if (SRC_ASSUME) begin : g_src_assume
        always @(posedge clk) begin
            if (!rst && stalled) begin
                m_hold:   assume (valid);
                m_stable: assume (!valid || data === held);
            end
            if (rst && in_rst) m_reset: assume (!valid);
        end
    end else begin : g_src
        always @(posedge clk) begin
            if (!rst && stalled) begin
                a_hold:   assert (valid);
                a_stable: assert (!valid || data === held);
            end
            if (rst && in_rst) a_reset: assert (!valid);
        end
    end

    // ── 接收方的规矩：不许让人一直等 ──
    if (MAX_WAIT > 0 && DST_ASSUME) begin : g_dst_assume
        always @(posedge clk)
            if (!rst && valid && !ready) m_wait: assume (waited != CW'(MAX_WAIT));
    end else if (MAX_WAIT > 0) begin : g_dst
        always @(posedge clk)
            if (!rst && valid && !ready) a_wait: assert (waited != CW'(MAX_WAIT));
    end

    // ── 覆盖 ──
    always @(posedge clk) begin
        if (!rst) begin
            c_xfer:  cover (valid && ready);
            c_stall: cover (valid && ready && stalled);
            c_b2b:   cover (valid && ready && moved);
        end
    end

`ifndef FORMAL
    // ── 只在仿真里有的部分：查 x；结束时报告看到了什么 ──
    if (CHECK_X) begin : g_known
        always @(posedge clk)
            if (!rst)
                a_known: assert (!$isunknown({valid, ready}) && !(valid && $isunknown(data)));
    end

    int n_xfer, n_stall, n_b2b;
    initial begin
        n_xfer  = 0;
        n_stall = 0;
        n_b2b   = 0;
    end
    always @(posedge clk) begin
        if (!rst && valid && ready) begin
            n_xfer <= n_xfer + 1;
            if (stalled) n_stall <= n_stall + 1;
            if (moved)   n_b2b   <= n_b2b + 1;
        end
    end

    // 一次传输都没见到，上面的断言就都是空洞地成立，一定要说出来。加了 +hs_report 才打印次数
    final begin
        if (n_xfer == 0)
            $display("%m：一次传输都没有见到，这个检查器等于没有挂");
        else if ($test$plusargs("hs_report"))
            $display("%m：传成 %0d 次，其中等过才传成的 %0d 次，紧接着上一次的 %0d 次",
                     n_xfer, n_stall, n_b2b);
    end
`endif
endmodule
