// 写缓冲：数据总线上所有的写都从这里出去，先进先出。
//
// 来源有三种：写穿（write-through）的 store、写设备、cache 换出的脏行（一行是一次 burst）。
// 流水线把要写的交进来就可以往下走，真正写到存储器是后台的事。
// 读存储器之前必须等这里全空（idle）：不会漏掉还堵在缓冲里的数据，也就不用比较地址。
module wbuf #(
    parameter int DEPTH      = 4,                       // 2 的幂，至少放得下一行
    parameter int LINE_WORDS = 4
) (
    input  logic        clk,
    input  logic        rst,
    // 放入一个字
    input  logic        push,
    input  logic [31:0] push_addr,
    input  logic [31:0] push_data,
    input  logic [3:0]  push_strb,
    input  logic        push_line,                      // 它属于一整行；这一行的字会连着放进来
    output logic        full,
    output logic        idle,                           // 全部写完，应答也都回来了
    output logic        err,                            // 最近完成的那次写出错
    // 总线。读事务占着总线时 hold = 1，这里就先不开始
    input  logic        hold,
    output logic        a_valid,
    input  logic        a_ready,
    output logic [31:0] a_addr,
    output logic [7:0]  a_len,
    output logic        w_valid,
    input  logic        w_ready,
    output logic [31:0] w_data,
    output logic [3:0]  w_strb,
    output logic        w_last,
    input  logic        r_valid,
    input  logic        r_err
);
    localparam int AW = $clog2(DEPTH);

    // ── 队列 ──
    logic [68:0] mem [DEPTH];
    logic [AW:0] wptr, rptr;                            // 多一位，用来区分空和满
    logic        empty, pop;
    logic        head_line;
    logic [31:0] head_addr, head_data;
    logic [3:0]  head_strb;
    assign empty = wptr == rptr;
    assign full  = wptr == {!rptr[AW], rptr[AW-1:0]};
    assign {head_line, head_addr, head_data, head_strb} = mem[rptr[AW-1:0]];
    always_ff @(posedge clk) begin
        if (push) mem[wptr[AW-1:0]] <= {push_line, push_addr, push_data, push_strb};
        if (rst) begin
            wptr <= '0;
            rptr <= '0;
        end else begin
            if (push) wptr <= wptr + 1'b1;
            if (pop)  rptr <= rptr + 1'b1;
        end
    end

    // ── 一次写事务：请求和数据各走各的，都送完了再等应答 ──
    logic       active, a_wait, w_wait;
    logic [7:0] left;                                   // 这个字之后还有几个字
    always_ff @(posedge clk) begin
        if (rst) begin
            active <= 1'b0;
            err    <= 1'b0;
        end else if (!active) begin
            if (!empty && !hold) begin
                active <= 1'b1;
                a_wait <= 1'b1;
                w_wait <= 1'b1;
                a_addr <= head_addr;
                a_len  <= head_line ? 8'(LINE_WORDS - 1) : 8'd0;
                left   <= head_line ? 8'(LINE_WORDS - 1) : 8'd0;
            end
        end else begin
            if (a_ready) a_wait <= 1'b0;
            if (pop) begin
                left <= left - 8'd1;
                if (left == 8'd0) w_wait <= 1'b0;
            end
            if (r_valid) begin
                active <= 1'b0;
                err    <= r_err;
            end
        end
    end
    assign a_valid = active && a_wait;
    assign w_valid = active && w_wait && !empty;
    assign w_data  = head_data;
    assign w_strb  = head_strb;
    assign w_last  = left == 8'd0;
    assign pop     = w_valid && w_ready;
    assign idle    = empty && !active;
endmodule
