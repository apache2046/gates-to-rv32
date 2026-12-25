// 量面积和频率用的外壳：一百多个端口接不到封装的引脚上，所以
//   输入从一个引脚串行移进一串触发器，再送给处理器；
//   输出先用触发器存一拍，再分几级异或成一位送出去。
// 这样处理器的每条路径两头都是触发器，报出来的频率就是它自己的，不含存储器。
// 外壳自己占的资源用空壳（EMPTY）量出来再减掉；只有一个口的核对应的空壳少接一组信号（ONE_PORT）。
// 两个 gnt 接成 1：存储器随时肯收请求，和量周期数时的测试台一样。
module shell (
    input  logic clk,
    input  logic rst,
    input  logic si,
    output logic so
);
    localparam int NI = 66;                     // rvalid + rdata，两个口
    localparam int NO = 103;                    // 取指口 1 + 32，访存口 1 + 32 + 1 + 4 + 32
    logic [NI-1:0] in;
    logic [NO-1:0] out, out_q;
    always_ff @(posedge clk) in <= {in[NI-2:0], si};

`ifdef EMPTY
  `ifdef ONE_PORT
    assign out = {33'd0, in[3:0], in};
  `else
    assign out = {in[36:0], in};
  `endif
`else
`ifdef DUT_PARAMS
    dut #(`DUT_PARAMS) u_dut (
`else
    dut u_dut (
`endif
        .clk, .rst, .i_gnt (1'b1), .d_gnt (1'b1),
        .i_rvalid (in[0]), .i_rdata (in[32:1]), .d_rvalid (in[33]), .d_rdata (in[65:34]),
        .d_req (out[0]), .d_addr (out[32:1]), .d_we (out[33]), .d_be (out[37:34]), .d_wdata (out[69:38]),
        .i_req (out[70]), .i_addr (out[102:71])
    );
`endif

    // 每级把 4 位并成 1 位：103 → 26 → 7 → 2 → 1
    logic [25:0] x1;
    logic [6:0]  x2;
    logic [1:0]  x3;
    logic [103:0] p0;
    logic [27:0]  p1;
    logic [7:0]   p2;
    assign p0 = {1'b0, out_q};
    assign p1 = {2'b00, x1};
    assign p2 = {1'b0, x2};
    always_ff @(posedge clk) begin
        out_q <= out;
        for (int i = 0; i < 26; i++) x1[i] <= ^p0[4*i +: 4];
        for (int i = 0; i < 7; i++)  x2[i] <= ^p1[4*i +: 4];
        for (int i = 0; i < 2; i++)  x3[i] <= ^p2[4*i +: 4];
        so <= ^x3;
    end
endmodule
