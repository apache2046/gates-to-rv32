// 只为了量大小和频率：FPGA 没有那么多脚，所以输入从一个 16 位的口一截一截移进来，输出先存一拍。
module fit #(
    parameter bit  ROW = 1,                    // 1：lee_row，0：lee_queue
    parameter int  W   = 64,
    parameter int  H   = 64,
    localparam int N   = 2 * W,
    localparam int XW  = $clog2(N),
    localparam int YW  = $clog2(H),
    localparam int AW  = $clog2(2 * W * H),
    localparam int B   = ROW ? N + YW : 2 * AW
) (
    input  logic        clk,
    input  logic        rst,
    input  logic        shift, map_we, start,
    input  logic [15:0] d,
    output logic        busy, done, found, step, full,
    output logic [AW-1:0] at
);
    logic [B-1:0] r;                           // 移进来的东西：一行地图，或者起点和终点
    always_ff @(posedge clk) if (shift) r <= {r[B-17:0], d};

    logic          b, dn, f, s, o;
    logic [AW-1:0] a;
    always_ff @(posedge clk) {busy, done, found, step, full, at} <= {b, dn, f, s, o, a};

    generate
        if (ROW) begin : g_row
            logic [YW-1:0] y;
            logic [XW-1:0] x;
            lee_row #(.W(W), .H(H)) u (
                .clk, .rst, .map_we, .map_y(r[N+:YW]), .map_wall(r[N-1:0]), .start,
                .src_x(r[0+:XW]), .src_y(r[XW+:YW]), .dst_x(r[XW+YW+:XW]), .dst_y(r[2*XW+YW+:YW]),
                .busy(b), .done(dn), .found(f), .step(s), .at_y(y), .at_x(x));
            assign a = {y, x};
            assign o = 1'b0;
        end else begin : g_queue
            lee_queue #(.W(W), .H(H), .Q(1024)) u (
                .clk, .rst, .map_we, .map_a(r[AW-1:0]), .map_wall(r[AW]), .start,
                .src(r[0+:AW]), .dst(r[AW+:AW]),
                .busy(b), .done(dn), .found(f), .step(s), .at(a), .full(o));
        end
    endgenerate
endmodule
