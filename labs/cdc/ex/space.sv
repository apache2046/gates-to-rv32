// 练习 ★★：异步 FIFO 的写入端想知道“现在还能连着写几个”，好决定要不要开始一次突发写。
// 在 afifo 的基础上多一个输出 in_space（wclk 域）：可以少报，绝不许多报；没有人读写、过了几个周期之后，应当正好等于空位数。
module space #(
    parameter int  WIDTH = 8,
    parameter int  DEPTH = 8,
    localparam int AW    = $clog2(DEPTH)
) (
    input  logic             wclk,
    input  logic             wrst,
    input  logic             in_valid,
    output logic             in_ready,
    input  logic [WIDTH-1:0] in_data,
    output logic [AW:0]      in_space,      // 0 – DEPTH
    input  logic             rclk,
    input  logic             rrst,
    output logic             out_valid,
    input  logic             out_ready,
    output logic [WIDTH-1:0] out_data
);
    logic [WIDTH-1:0] mem [DEPTH];
    logic [AW:0]      wbin, wgray, rbin, rgray;
    logic [AW:0]      rgray_w, wgray_r;             // 对面的指针，同步过来的格雷码
    logic             push, pop;

    // ── wclk 域 ──
    assign in_ready = (wgray != {~rgray_w[AW:AW-1], rgray_w[AW-2:0]});
    assign push     = in_valid && in_ready;
    gray_cnt #(.W(AW + 1)) u_wptr (.clk(wclk), .rst(wrst), .inc(push), .bin(wbin), .gray(wgray));
    always_ff @(posedge wclk) if (push) mem[wbin[AW-1:0]] <= in_data;

    // ── rclk 域 ──
    assign out_valid = (rgray != wgray_r);
    assign pop       = out_valid && out_ready;
    gray_cnt #(.W(AW + 1)) u_rptr (.clk(rclk), .rst(rrst), .inc(pop), .bin(rbin), .gray(rgray));
    assign out_data = mem[rbin[AW-1:0]];

    for (genvar i = 0; i <= AW; i++) begin : g_sync
        sync2 u_r2w (.clk(wclk), .d(rgray[i]), .q(rgray_w[i]));
        sync2 u_w2r (.clk(rclk), .d(wgray[i]), .q(wgray_r[i]));
    end

    // TODO：下面这一句总是少报，但几乎没有用。把它换成真的
    assign in_space = '0;

    logic unused;
    assign unused = &{1'b0, wbin[AW], rbin[AW]};
endmodule
