// 量频率用的外壳。加速器有两百多根端口，封装上没有这么多引脚。
//   输入从一个引脚串行移进一长串触发器；输出先存一个周期，再一层层异或成一位送出去。
//   这样里面每条路径的两头都是触发器，nextpnr 报的频率就是它自己的。数资源的时候不用这层外壳，直接综合模块本身。
module synth_top #(
    parameter int WHAT = 8                 // 1：custom_unit；4、8：accel，阵列有这么大
) (
    input  logic clk,
    input  logic rst,
    input  logic si,
    output logic so
);
    localparam int NI = 108, NO = 116;
    logic [NI-1:0] in;
    logic [NO-1:0] out, out_q;
    always_ff @(posedge clk) in <= {in[NI-2:0], si};

    if (WHAT == 1) begin : g_unit
        custom_unit u (
            .clk, .rst, .start(in[0]), .funct3(in[3:1]), .funct7(in[10:4]), .rs1(in[42:11]), .rs2(in[74:43]),
            .done(out[0]), .result(out[32:1]), .bad(out[33])
        );
        assign out[NO-1:34] = '0;
    end else begin : g_accel
        accel #(.N(WHAT)) u (
            .clk, .rst, .psel(in[0]), .penable(in[1]), .pwrite(in[2]), .paddr(in[34:3]), .pwdata(in[66:35]), .pstrb(in[70:67]),
            .prdata(out[31:0]), .pready(out[32]), .pslverr(out[33]), .m_req(out[114:34]), .m_rsp(in[107:71]), .irq(out[115])
        );
    end

    logic [28:0] x1;                       // 116 → 29 → 8 → 1
    logic [7:0]  x2;
    always_ff @(posedge clk) begin
        out_q <= out;
        for (int i = 0; i < 29; i++) x1[i] <= ^out_q[4*i +: 4];
        for (int i = 0; i < 7; i++)  x2[i] <= ^x1[4*i +: 4];
        x2[7] <= x1[28];
        so    <= ^x2;
    end
endmodule
