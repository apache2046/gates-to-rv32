// 练习：四个 32 位寄存器，接在 AXI4-Lite 上。写它的人只用“客气的主设备”试过，全部通过。
// 换成真实的主设备就出错。握手里有三处错误，把它们找出来改掉。寄存器的部分是对的。
module axil_fix (
    input  logic        clk,
    input  logic        rst,
    input  logic        awvalid,
    output logic        awready,
    input  logic [31:0] awaddr,
    input  logic        wvalid,
    output logic        wready,
    input  logic [31:0] wdata,
    input  logic [3:0]  wstrb,
    output logic        bvalid,
    input  logic        bready,
    output logic [1:0]  bresp,
    input  logic        arvalid,
    output logic        arready,
    input  logic [31:0] araddr,
    output logic        rvalid,
    input  logic        rready,
    output logic [31:0] rdata,
    output logic [1:0]  rresp
);
    logic [31:0] regs [0:3];
    logic        aw_full, w_full, do_write;
    logic [1:0]  aw_idx;
    logic [31:0] w_data;
    logic [3:0]  w_strb;

    assign awready  = !aw_full;
    assign wready   = !w_full;
    assign do_write = aw_full && w_full && !bvalid;
    assign bresp    = 2'b00;

    always_ff @(posedge clk) begin
        if (rst) begin
            aw_full <= 1'b0;
            w_full  <= 1'b0;
            bvalid  <= 1'b0;
        end else begin
            if (awvalid && awready) begin
                aw_full <= 1'b1;
                aw_idx  <= awaddr[3:2];
            end
            if (wvalid) begin
                w_full <= 1'b1;
                w_data <= wdata;
                w_strb <= wstrb;
            end
            bvalid <= do_write;
            if (do_write) begin
                aw_full <= 1'b0;
                w_full  <= 1'b0;
                for (int i = 0; i < 4; i++)
                    if (w_strb[i]) regs[aw_idx][8*i +: 8] <= w_data[8*i +: 8];
            end
        end
    end

    assign arready = 1'b1;
    assign rresp   = 2'b00;
    always_ff @(posedge clk) begin
        if (rst) begin
            rvalid <= 1'b0;
        end else if (arvalid && arready) begin
            rvalid <= 1'b1;
            rdata  <= regs[araddr[3:2]];
        end else if (rready) begin
            rvalid <= 1'b0;
        end
    end

    logic unused;
    assign unused = &{1'b0, bready, awaddr[31:4], awaddr[1:0], araddr[31:4], araddr[1:0]};
endmodule
