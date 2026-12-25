// 取号机，换成 AXI4-Lite 的插头。寄存器和 apb_ticket 一样：
//   0x0  NEXT 读：拿到当前的号，然后加 1；写：改下一个号      0x4  TAKEN 读：一共发出去几张
// 五个通道各握各的手。所有的 ready、valid 都直接来自触发器，输入到输出之间没有组合路径。
module axil_ticket (
    input  logic        clk,
    input  logic        rst,
    // 写地址 AW
    input  logic        awvalid,
    output logic        awready,
    input  logic [31:0] awaddr,
    // 写数据 W
    input  logic        wvalid,
    output logic        wready,
    input  logic [31:0] wdata,
    input  logic [3:0]  wstrb,
    // 写响应 B
    output logic        bvalid,
    input  logic        bready,
    output logic [1:0]  bresp,
    // 读地址 AR
    input  logic        arvalid,
    output logic        arready,
    input  logic [31:0] araddr,
    // 读数据 R
    output logic        rvalid,
    input  logic        rready,
    output logic [31:0] rdata,
    output logic [1:0]  rresp
);
    localparam logic [1:0] OKAY = 2'b00, SLVERR = 2'b10;

    logic [31:0] next, taken;

    // ── 写：地址和数据谁先到都行。各有一个格子，收下就放进去；两个格子都满了，才真的写 ──
    logic        aw_full, w_full, do_write;
    logic [9:0]  aw_word;
    logic [31:0] w_data;
    logic [3:0]  w_strb;
    assign awready  = !aw_full;
    assign wready   = !w_full;
    assign do_write = aw_full && w_full && !bvalid;          // 上一次的响应还没被取走，就先不写

    // ── 读：手里没有等着被取走的数据，才收下一个地址 ──
    logic        do_read;
    logic [9:0]  ar_word, ar_held;
    assign arready = !rvalid;
    assign rdata   = (ar_held == 10'd0) ? next - 32'd1 : (ar_held == 10'd1) ? taken : 32'd0;
    assign do_read = arvalid && arready;
    assign ar_word = araddr[11:2];

    always_ff @(posedge clk) begin
        if (rst) begin
            {aw_full, w_full, bvalid, rvalid} <= 4'b0000;
            {bresp, rresp} <= {OKAY, OKAY};
            next  <= 32'd0;
            taken <= 32'd0;
        end else begin
            if (awvalid && awready) begin
                aw_full <= 1'b1;
                aw_word <= awaddr[11:2];
            end
            if (wvalid && wready) begin
                w_full <= 1'b1;
                w_data <= wdata;
                w_strb <= wstrb;
            end
            if (bvalid && bready) bvalid <= 1'b0;
            if (rvalid && rready) rvalid <= 1'b0;

            if (do_read) begin
                rvalid  <= 1'b1;
                rresp   <= (ar_word <= 10'd1) ? OKAY : SLVERR;
                ar_held <= ar_word;
                if (ar_word == 10'd0) begin
                    next  <= next + 32'd1;
                    taken <= taken + 32'd1;
                end
            end
            if (do_write) begin                              // 写在读的后面：同一个周期又读又写 NEXT，写的值留下
                aw_full <= 1'b0;
                w_full  <= 1'b0;
                bvalid  <= 1'b1;
                bresp   <= (aw_word <= 10'd1) ? OKAY : SLVERR;
                if (aw_word == 10'd0)
                    for (int i = 0; i < 4; i++)
                        if (w_strb[i]) next[8*i +: 8] <= w_data[8*i +: 8];
            end
        end
    end

    logic unused;
    assign unused = &{1'b0, awaddr[31:12], awaddr[1:0], araddr[31:12], araddr[1:0]};
endmodule
