// 片上 RAM，挂在 mbus 上。和 soc/rtl/mbus_ram.sv 一样快，但是存储器只有一个口：
// UP5K 的 SPRAM 是单口的，芯片上的单口宏也比双口的小一半。读和写从来不在同一个周期，所以一个口够用。
module mbus_sram #(
    parameter int WORDS = 32768              // 32 位的字数，2 的幂
) (
    input  logic           clk,
    input  logic           rst,
    input  mbus_pkg::req_t req,
    output mbus_pkg::rsp_t rsp
);
    localparam int AW = $clog2(WORDS);
    typedef enum logic [1:0] {IDLE, READ, WRITE, DONE} state_t;
    state_t        state;
    logic [AW-1:0] next;                     // 下一次碰存储器，要碰哪个字
    logic [7:0]    left;                     // 这一拍之后还有几拍

    logic          rd, wr;
    logic [AW-1:0] addr;
    logic [31:0]   rdata;
    assign rd   = (state == IDLE && req.a_valid && !req.a_write) || (state == READ && req.r_ready && left != 8'd0);
    assign wr   = (state == WRITE) && req.w_valid;
    assign addr = (state == IDLE) ? req.a_addr[AW+1:2] : next;
    mem_1rw #(.DEPTH(WORDS)) u_mem (
        .clk, .en(rd || wr), .we(req.w_strb & {4{state == WRITE}}), .addr, .wdata(req.w_data), .rdata
    );

    always_comb begin
        rsp         = '0;
        rsp.a_ready = (state == IDLE);
        rsp.w_ready = (state == WRITE);
        rsp.r_valid = (state == READ) || (state == DONE);
        rsp.r_data  = rdata;
        rsp.r_last  = (state == DONE) || (left == 8'd0);
    end

    always_ff @(posedge clk) begin
        if (rd || wr)                        next  <= addr + 1'b1;
        else if (state == IDLE)              next  <= addr;                  // 写：数据来了再碰
        if (state == IDLE)                   left  <= req.a_len;
        else if (state == READ && req.r_ready) left <= left - 8'd1;
        case (state)
            IDLE:    if (req.a_valid)        state <= state_t'(req.a_write ? WRITE : READ);
            READ:    if (req.r_ready && left == 8'd0) state <= IDLE;
            WRITE:   if (req.w_valid && req.w_last)   state <= DONE;
            default: if (req.r_ready)        state <= IDLE;
        endcase
        if (rst) state <= IDLE;
    end

    logic unused;
    assign unused = &{1'b0, req.a_addr[31:AW+2], req.a_addr[1:0]};
endmodule
