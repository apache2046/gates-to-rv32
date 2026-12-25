// 挂在 mbus 上的 RAM。存储器是同步读的，能映射成块 RAM；burst 的后几拍每个周期给一个字。
//   LATENCY：收下读请求之后，第几个周期给出第一拍数据（最小 1）。写完最后一拍到给出响应也是这么久。
//   仿真里把它调大，就得到一块“远处的、慢的”内存。
module mbus_ram #(
    parameter int WORDS   = 16384,          // 32 位的字数，2 的幂
    parameter int LATENCY = 1,
    parameter     INIT    = ""              // 上电时装进来的内容（$readmemh 格式，每行一个字）；空 = 不装
) (
    input  logic           clk,
    input  logic           rst,
    input  mbus_pkg::req_t req,
    output mbus_pkg::rsp_t rsp
);
    localparam int AW = $clog2(WORDS);
    localparam int CW = $clog2(LATENCY + 1);

    typedef enum logic [2:0] {IDLE, WAIT, READ, WRITE, DONE} state_t;
    state_t        state;
    logic [AW-1:0] addr;                    // 正在处理的字
    logic [7:0]    left;                    // 这一拍之后还有几拍
    logic [CW-1:0] cnt;                     // 还要等几个周期
    logic          is_write;

    // ── 存储器：一个写口，一个同步读口 ──
    logic [31:0]   mem [0:WORDS-1] /* verilator public_flat_rw */;
    logic [31:0]   rdata;
    logic [AW-1:0] raddr;
    logic          re, we;
    logic [3:0]    strb;
    logic [31:0]   wdata;
    assign strb  = req.w_strb;
    assign wdata = req.w_data;

    initial if (INIT != "") $readmemh(INIT, mem);

    always_ff @(posedge clk) begin
        for (int i = 0; i < 4; i++)
            if (we && strb[i]) mem[addr][8*i +: 8] <= wdata[8*i +: 8];
        if (re) rdata <= mem[raddr];        // 没有 re 就保持：对方没取走之前，数据不会变
    end

    // 收下请求的那个周期就把地址交给存储器，下个周期数据就在手里；之后每取走一拍，马上去读下一个字
    logic taken;
    assign taken = (state == READ) && req.r_ready;
    assign re    = (state == IDLE && req.a_valid) || taken;
    assign raddr = (state == IDLE) ? req.a_addr[AW+1:2] : addr + 1'b1;
    assign we    = (state == WRITE) && req.w_valid;

    always_comb begin
        rsp         = '0;
        rsp.a_ready = (state == IDLE);
        rsp.w_ready = (state == WRITE);
        rsp.r_valid = (state == READ) || (state == DONE);
        rsp.r_data  = rdata;
        rsp.r_last  = (state == DONE) || (left == 8'd0);
    end

    always_ff @(posedge clk) begin
        if (rst) begin
            state    <= IDLE;
            addr     <= '0;
            left     <= 8'd0;
            cnt      <= '0;
            is_write <= 1'b0;
        end else begin
            case (state)
                IDLE: if (req.a_valid) begin
                    addr     <= req.a_addr[AW+1:2];
                    left     <= req.a_len;
                    is_write <= req.a_write;
                    cnt      <= CW'(LATENCY - 1);
                    if (req.a_write)       state <= WRITE;
                    else if (LATENCY == 1) state <= READ;
                    else                   state <= WAIT;
                end
                WRITE: if (req.w_valid) begin
                    addr <= addr + 1'b1;
                    if (req.w_last) begin
                        if (LATENCY == 1) state <= DONE;
                        else              state <= WAIT;
                    end
                end
                WAIT: begin
                    cnt <= cnt - 1'b1;
                    if (cnt == CW'(1)) begin
                        if (is_write) state <= DONE;
                        else          state <= READ;
                    end
                end
                READ: if (req.r_ready) begin
                    addr <= addr + 1'b1;
                    left <= left - 8'd1;
                    if (left == 8'd0) state <= IDLE;
                end
                DONE: if (req.r_ready) state <= IDLE;
                default: state <= IDLE;
            endcase
        end
    end

    logic unused;                           // 高位地址由互连译码，这里不看
    assign unused = &{1'b0, req.a_addr[31:AW+2], req.a_addr[1:0]};
endmodule
