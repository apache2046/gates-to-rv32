// 练习：clk 那一半是空的，把它写出来。检查：make grade-bridge
// 过桥：把一次 DMI 访问从 tck 这边送到 clk 那边，做完了把结果送回来。
//   过同步器的只有两根线，req 和 ack，各翻一次代表一件事。地址和数据不过同步器：它们摆在寄存器里不动，
//   等对面看见 req 翻了再来拿，那时早就稳了。
//   tck 随时会停。所以“数据摆好”和“翻 req”在同一个上升沿上完成：之后就算 tck 再也不动，clk 那边也能把事做完。
module dmi_cdc (
    // ── tck 这边 ──
    input  logic        tck,
    input  logic        start,              // 开始一次访问；busy = 1 时不许给
    input  logic        write,
    input  logic [6:0]  addr,
    input  logic [31:0] wdata,
    output logic        busy,               // 上一次还没有做完
    output logic [6:0]  last_addr,          // 上一次访问的是哪个寄存器
    output logic [31:0] rdata,              // 它的结果，busy = 0 时有效
    // ── clk 这边：dmi_valid 只高一个周期，读的结果要在同一个周期给出来 ──
    input  logic        clk,
    input  logic        rst,
    output logic        dmi_valid,
    output logic        dmi_write,
    output logic [6:0]  dmi_addr,
    output logic [31:0] dmi_wdata,
    input  logic [31:0] dmi_rdata
);
    // ── tck 域 ──
    logic        req, ack_t, hold_write;
    logic [31:0] hold_wdata;
    always_ff @(posedge tck)
        if (start) begin
            hold_write <= write;
            last_addr  <= addr;
            hold_wdata <= wdata;
            req        <= ~req;
        end

    logic ack, req_c;
    dbg_sync2 u_ack (.clk(tck), .d(ack), .q(ack_t));
    assign busy = req != ack_t;

    // ── clk 域 ──
    // TODO：
    //   1. 用 dbg_sync2 把 req 同步过来，叫 req_c
    //   2. req_c 和 ack 不一样，就是来了一次访问：把 hold_write、last_addr、hold_wdata 拿过来，dmi_valid 高一个周期
    //   3. dmi_valid 的那个周期，把 dmi_rdata 收进 rdata，同时翻 ack
    //   4. 复位期间不能凭空多做一次：req 上电时是 0 是 1 说不准
    assign req_c     = 1'b0;
    assign ack       = 1'b0;
    assign rdata     = 32'd0;
    assign dmi_valid = 1'b0;
    assign dmi_write = 1'b0;
    assign dmi_addr  = 7'd0;
    assign dmi_wdata = 32'd0;
endmodule
