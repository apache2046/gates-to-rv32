// 骨架和 axil_ticket 相同：两个格子、一次写、一次读。换掉的只是中间那几个寄存器
module axil_gpio (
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
    output logic [1:0]  rresp,
    input  logic [31:0] pins_in,
    output logic [31:0] pins_out
);
    logic        aw_full, w_full, do_write;
    logic [9:0]  aw_word, ar_word;
    logic [31:0] w_data, mask;
    logic [3:0]  w_strb;
    assign awready  = !aw_full;
    assign wready   = !w_full;
    assign do_write = aw_full && w_full && !bvalid;
    assign mask     = {{8{w_strb[3]}}, {8{w_strb[2]}}, {8{w_strb[1]}}, {8{w_strb[0]}}};

    always_ff @(posedge clk) begin
        if (rst) begin
            aw_full  <= 1'b0;
            w_full   <= 1'b0;
            bvalid   <= 1'b0;
            bresp    <= 2'b00;
            pins_out <= 32'd0;
        end else begin
            if (awvalid && awready) begin aw_full <= 1'b1; aw_word <= awaddr[11:2]; end
            if (wvalid && wready) begin w_full <= 1'b1; w_data <= wdata; w_strb <= wstrb; end
            if (bvalid && bready) bvalid <= 1'b0;
            if (do_write) begin
                aw_full <= 1'b0;
                w_full  <= 1'b0;
                bvalid  <= 1'b1;
                bresp   <= (aw_word <= 10'd2) ? 2'b00 : 2'b10;
                if (aw_word == 10'd0) pins_out <= (pins_out & ~mask) | (w_data & mask);
                if (aw_word == 10'd2) pins_out <= pins_out ^ (w_data & mask);
            end
        end
    end

    assign arready = !rvalid;
    assign ar_word = araddr[11:2];
    always_ff @(posedge clk) begin
        if (rst) begin
            rvalid <= 1'b0;
            rresp  <= 2'b00;
        end else begin
            if (rvalid && rready) rvalid <= 1'b0;
            if (arvalid && arready) begin
                rvalid <= 1'b1;
                rresp  <= (ar_word <= 10'd2) ? 2'b00 : 2'b10;
                rdata  <= (ar_word == 10'd0) ? pins_out : (ar_word == 10'd1) ? pins_in : 32'd0;
            end
        end
    end

    logic unused;
    assign unused = &{1'b0, awaddr[31:12], awaddr[1:0], araddr[31:12], araddr[1:0]};
endmodule
