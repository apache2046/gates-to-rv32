// 转接头：左边是 mbus 的主设备（比如处理器的一个口），右边是一个 AXI4 的 Manager 口。
// 两边的握手规矩相同，mbus 又一次只做一件事，所以几乎全是连线，没有一个触发器。
module mbus_axi (
    input  mbus_pkg::req_t req,
    output mbus_pkg::rsp_t rsp,
    // 写地址
    output logic        awvalid,
    input  logic        awready,
    output logic [31:0] awaddr,
    output logic [7:0]  awlen,
    output logic [2:0]  awsize,
    output logic [1:0]  awburst,
    // 写数据
    output logic        wvalid,
    input  logic        wready,
    output logic [31:0] wdata,
    output logic [3:0]  wstrb,
    output logic        wlast,
    // 写响应
    input  logic        bvalid,
    output logic        bready,
    input  logic [1:0]  bresp,
    // 读地址
    output logic        arvalid,
    input  logic        arready,
    output logic [31:0] araddr,
    output logic [7:0]  arlen,
    output logic [2:0]  arsize,
    output logic [1:0]  arburst,
    // 读数据
    input  logic        rvalid,
    output logic        rready,
    input  logic [31:0] rdata,
    input  logic [1:0]  rresp,
    input  logic        rlast
);
    localparam logic [2:0] SIZE4 = 3'b010;         // 每拍 2^2 = 4 个字节
    localparam logic [1:0] INCR  = 2'b01;          // 每拍地址加 4

    // 请求：读走 AR，写走 AW
    assign arvalid = req.a_valid && !req.a_write;
    assign awvalid = req.a_valid &&  req.a_write;
    assign {araddr, arlen, arsize, arburst} = {req.a_addr, req.a_len, SIZE4, INCR};
    assign {awaddr, awlen, awsize, awburst} = {req.a_addr, req.a_len + 8'd1, SIZE4, INCR};

    // 写数据：一对一
    assign wvalid = req.w_valid;
    assign {wdata, wstrb, wlast} = {req.w_data, req.w_strb, req.w_last};

    // 响应：R 和 B 合成一个。同一时间只有一次访问，所以两个 valid 不会同时为 1
    assign rready = req.r_ready;
    assign bready = req.r_ready;
    always_comb begin
        rsp.a_ready = req.a_write ? awready : arready;
        rsp.w_ready = wready;
        rsp.r_valid = rvalid || bvalid;
        rsp.r_data  = rdata;
        rsp.r_err   = bvalid ? bresp[1] : rresp[1];     // 1x 是两种错误：SLVERR、DECERR
        rsp.r_last  = bvalid || rlast;
    end

    logic unused;
    assign unused = &{1'b0, bresp[0], rresp[0]};        // 01 是独占访问用的 EXOKAY，这里不会出现
endmodule
