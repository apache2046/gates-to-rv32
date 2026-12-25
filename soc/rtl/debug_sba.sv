// 系统总线访问（System Bus Access）：调试模块自己做总线的主设备，不用停下处理器就能读写内存和外设。规范 1.0 的 3.10 和 3.14.22 节。
//   sbcs（38）        怎么读写：每次几个字节、地址要不要自己往前走、写了地址或读了数据要不要接着读下一个；还有出错的记录
//   sbaddress0（39）  地址。sbreadonaddr = 1 时，写它就触发一次读
//   sbdata0（3c）     数据。写它就触发一次写；sbreadondata = 1 时，读它会顺便把下一个字读进来
// 它看到的是总线上的内存。处理器的 D-cache 里要是有更新的数据还没有写回去，这里看不见。
module debug_sba (
    input  logic            clk,
    input  logic            rst,
    input  logic            active,                 // dmactive：0 时寄存器回到初值
    input  logic            bus_rst,                // ndmreset：总线正在复位，走了一半的访问作废
    input  logic            dmi_valid,
    input  logic            dmi_write,
    input  logic [6:0]      dmi_addr,
    input  logic [31:0]     dmi_wdata,
    output logic [31:0]     dmi_rdata,              // 地址不归这里管时是 0
    output mbus_pkg::req_t  m_req,
    input  mbus_pkg::rsp_t  m_rsp
);
    localparam logic [6:0] SBCS = 7'h38, SBADDRESS0 = 7'h39, SBDATA0 = 7'h3c;
    localparam logic [2:0] E_ADDRESS = 3'd2, E_ALIGN = 3'd3, E_SIZE = 3'd4;

    logic        on_addr, autoinc, on_data, busyerror;                  // sbcs 的各个字段
    logic [2:0]  size, error;
    logic [31:0] address, data;
    logic        busy, a_valid, w_valid, is_write;                      // 正在走的这一次访问
    logic [1:0]  span;

    // ── 调试器在做什么 ──
    logic wr_cs, wr_addr, wr_data, rd_data, clean, go_read, go_write, go, aligned;
    logic [1:0] low;                                                    // 这一次要访问的地址的低两位
    assign wr_cs    = dmi_valid && dmi_write  && dmi_addr == SBCS;
    assign wr_addr  = dmi_valid && dmi_write  && dmi_addr == SBADDRESS0;
    assign wr_data  = dmi_valid && dmi_write  && dmi_addr == SBDATA0;
    assign rd_data  = dmi_valid && !dmi_write && dmi_addr == SBDATA0;
    assign clean    = error == 3'd0 && !busyerror;                      // 出过错，在调试器清掉之前不再动总线
    assign go_read  = clean && ((wr_addr && on_addr) || (rd_data && on_data));
    assign go_write = clean && wr_data;
    assign go       = active && !busy && (go_read || go_write);
    assign low      = wr_addr ? dmi_wdata[1:0] : address[1:0];
    assign aligned  = size == 3'd0 || (size == 3'd1 && !low[0]) || (size == 3'd2 && low == 2'd0);

    logic done;
    assign done = busy && m_rsp.r_valid;

    always_ff @(posedge clk) begin
        // ── 总线这一侧：valid 举起来，等到 ready 才放下；调试器这时关掉 dmactive，也不能中途撤走 ──
        if (rst || bus_rst) begin
            busy    <= 1'b0;
            a_valid <= 1'b0;
            w_valid <= 1'b0;
        end else if (go && size <= 3'd2 && aligned) begin
            busy     <= 1'b1;
            a_valid  <= 1'b1;
            w_valid  <= go_write;
            is_write <= go_write;
            span     <= size[1:0];
        end else begin
            if (m_rsp.a_ready) a_valid <= 1'b0;
            if (m_rsp.w_ready) w_valid <= 1'b0;
            if (done)          busy    <= 1'b0;
        end

        // ── sbcs ──
        if (rst || !active) begin
            {on_addr, autoinc, on_data, busyerror} <= 4'd0;
            size  <= 3'd2;
            error <= 3'd0;
        end else begin
            if (wr_cs && !busy) begin
                on_addr   <= dmi_wdata[20];
                size      <= dmi_wdata[19:17];
                autoinc   <= dmi_wdata[16];
                on_data   <= dmi_wdata[15];
                error     <= error & ~dmi_wdata[14:12];                 // 写 1 清掉
                busyerror <= busyerror && !dmi_wdata[22];
            end
            if (busy && (wr_addr || wr_data || rd_data)) busyerror <= 1'b1;
            if (go && size > 3'd2)        error <= E_SIZE;
            else if (go && !aligned)      error <= E_ALIGN;
            else if (done && m_rsp.r_err) error <= E_ADDRESS;
        end

        // ── 地址和数据 ──  总线正忙的时候不许动：它们正摆在总线上
        if (rst) begin
            address <= 32'd0;
            data    <= 32'd0;
        end else if (!busy) begin
            if (!active) {address, data} <= 64'd0;
            else begin
                if (wr_addr)          address <= dmi_wdata;
                if (wr_data && clean) data    <= dmi_wdata;
            end
        end else if (done && !m_rsp.r_err) begin
            if (!is_write) data    <= m_rsp.r_data >> {address[1:0], 3'b000};       // 字节在哪一段由地址决定，移到最低位
            if (autoinc)   address <= address + (32'd1 << span);
        end
    end

    always_comb begin
        m_req         = '0;
        m_req.a_valid = a_valid;
        m_req.a_addr  = address;
        m_req.a_write = is_write;
        m_req.w_valid = w_valid;
        m_req.w_last  = 1'b1;
        m_req.r_ready = 1'b1;
        case (span)                                 // 窄的写：数据每一段都放一份，用 w_strb 说明哪几个字节算数
            2'd0:    begin m_req.w_data = {4{data[7:0]}};  m_req.w_strb = 4'b0001 << address[1:0]; end
            2'd1:    begin m_req.w_data = {2{data[15:0]}}; m_req.w_strb = 4'b0011 << address[1:0]; end
            default: begin m_req.w_data = data;            m_req.w_strb = 4'b1111; end
        endcase
    end

    always_comb
        case (dmi_addr)
            SBCS:       dmi_rdata = {3'd1, 6'd0, busyerror, busy, on_addr, size, autoinc, on_data, error, 7'd32, 5'b00111};
            SBADDRESS0: dmi_rdata = address;
            SBDATA0:    dmi_rdata = data;
            default:    dmi_rdata = 32'd0;
        endcase

    logic unused;
    assign unused = m_rsp.r_last;                   // 每次只要一拍，不用看
endmodule
