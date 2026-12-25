// 故意写错的版本：数据摆好以后，隔一拍才翻 req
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
    logic        req, ack_t, hold_write, go;
    logic [31:0] hold_wdata;
    always_ff @(posedge tck) begin
        go <= start;
        if (go) req <= ~req;
        if (start) begin
            hold_write <= write;
            last_addr  <= addr;
            hold_wdata <= wdata;
        end
    end

    logic ack, req_c;
    dbg_sync2 u_ack (.clk(tck), .d(ack), .q(ack_t));
    assign busy = req != ack_t;

    // ── clk 域：看见 req 翻了，先把地址和数据拿过来；下个周期交给 Debug Module，同时收下结果，翻 ack ──
    dbg_sync2 u_req (.clk(clk), .d(req), .q(req_c));
    always_ff @(posedge clk) begin
        if (rst) begin
            // req 没有复位：上电时它是 0 还是 1 说不准，而 tck 可能一个沿都没有来过。
            // 所以复位期间让 ack 跟着它走，不管它是几，都当作“已经做过了”
            ack       <= req_c;
            dmi_valid <= 1'b0;
        end else if (dmi_valid) begin
            ack       <= req_c;
            rdata     <= dmi_rdata;         // 和 ack 同一个沿：对面看见 ack 的时候，结果已经稳了
            dmi_valid <= 1'b0;
        end else if (req_c != ack) begin
            dmi_write <= hold_write;
            dmi_addr  <= last_addr;
            dmi_wdata <= hold_wdata;
            dmi_valid <= 1'b1;
        end
    end
endmodule
