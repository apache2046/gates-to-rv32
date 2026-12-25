// 写错的版本：和正确的那一份只差一处
// 收结果：阵列算完一对，把 N × N 个和一个接一个地挪出来，舍入成 8 位（或者原样留着 32 位），写回内存。
//   输出按输入来放：第 j 个输入的结果从 o_addr + j × o_stride 开始，依次是第 0、1、2 … 行权重的。
//   它是一个只会写的 mbus 主设备。同一个输入的 N 个结果连在一起，用一次 burst 写完；凑数的那几个，w_strb 是 0。
module accel_out #(
    parameter int N = 8
) (
    input  logic               clk,
    input  logic               rst,
    input  logic               go,
    input  logic               raw,                // 1：写 32 位的和；0：写舍入之后的 8 位
    input  logic [15:0]        mult,
    input  logic [5:0]         shift_by,
    input  logic [7:0]         zero,
    input  logic [31:0]        o_addr,             // 起点和间隔都要对齐到一次 burst 的大小：raw 时 4N 个字节，否则 N 个
    input  logic [31:0]        o_stride,
    input  logic [15:0]        w_tiles,
    // 喂数的那一边
    input  logic               take,               // 这个周期送出了一对的最后一列
    input  logic [$clog2(N):0] take_rows,          // 这一对里有几行、几列是真的
    input  logic [$clog2(N):0] take_cols,
    output logic               busy,               // 结果还没有全部离开阵列：下一对的最后一列先别送
    // 阵列
    output logic               shift,
    input  logic [31:0]        res,
    // 总线
    output mbus_pkg::req_t     req,
    input  mbus_pkg::rsp_t     rsp,
    output logic               idle,               // 全部写进内存了
    output logic               err
);
    localparam int LN = $clog2(N);
    localparam int DF = 4 * N;                     // FIFO 能放几个字
    localparam int CW = $clog2(DF) + 1;

    // ───────────────────────── 把结果从阵列里挪出来 ─────────────────────────
    // 最后一列比 take 晚 2 个周期进阵列；再过 2N 个周期，最远的那个单元也抄好了
    logic [LN+1:0] settle;
    logic [LN:0]   rows, cols;
    logic [LN-1:0] i, j;                           // 正在出口上的，是第 j 个输入、第 i 行权重的结果
    logic          room, keep, stop;
    assign shift = busy && settle == '0 && room;
    assign keep  = {1'b0, i} < rows;               // 这个结果是真的
    assign stop  = {1'b0, j} == cols - 1'b1;       // 这一对里的最后一列；再后面全是凑数的，不用挪了

    always_ff @(posedge clk) begin
        if (rst) begin
            busy <= 1'b0;
            {settle, rows, cols, i, j} <= '0;
        end else if (take) begin
            busy   <= 1'b1;
            settle <= (LN+2)'(2 * N + 1);
            rows   <= take_rows;
            cols   <= take_cols;
            {i, j} <= '0;
        end else if (settle != '0) begin
            settle <= settle - 1'b1;
        end else if (shift) begin
            i <= i + 1'b1;
            if (i == '1) begin
                j <= j + 1'b1;
                if (stop) busy <= 1'b0;
            end
        end
    end

    // ───────────────────────── 舍入，四个字节拼成一个字 ─────────────────────────
    logic       q_valid, q_keep, q_stop, q_busy;
    logic [7:0] q;
    accel_quant #(.TAG(2)) u_quant (
        .clk, .rst, .mult, .shift(shift_by), .zero, .in_valid(shift && !raw), .acc(res), .in_tag({stop, keep}),
        .out_valid(q_valid), .out(q), .out_tag({q_stop, q_keep}), .busy(q_busy)
    );

    logic [7:0]  b;                                // 凑数的结果是缓冲里的旧数算出来的，写成 0，别让它上总线
    logic [1:0]  lane;
    logic [23:0] low;                              // 已经到了的低三个字节
    logic [2:0]  low_keep;
    assign b = q_keep ? q : 8'd0;
    always_ff @(posedge clk) begin
        if (rst) begin
            lane <= 2'd0;
        end else if (q_valid) begin
            lane     <= lane + 2'd1;
            low      <= {b, low[23:8]};
            low_keep <= {q_keep, low_keep[2:1]};
        end
    end

    logic          push, pop, empty, full, dout_stop;
    logic [36:0]   din, dout;                      // {最后一列, w_strb, w_data}
    logic [CW-1:0] count;
    assign push = raw ? shift : (q_valid && lane == 2'd3);
    assign din  = raw ? {stop, {4{keep}}, keep ? res : 32'd0} : {q_stop, q_keep, low_keep, b, low};
    sfifo #(.W(37), .DEPTH(DF)) u_fifo (.clk, .rst, .clear(go), .push, .din, .pop, .dout, .empty, .full, .count);
    assign room = count < CW'(DF - 2);             // 舍入的三级里最多还有一个字没有落地，给它留着地方

    // ───────────────────────── 攒够一次 burst 就写 ─────────────────────────
    logic        a_todo, w_todo, waiting;          // 请求、数据还没有交出去；还没有收到响应
    logic [7:0]  len, sent;
    logic [31:0] addr, tile, batch;                // 这次写到哪里；这一对的起点；这一批输入的起点
    logic [31:0] batch_next, tile_next;
    logic [15:0] wt;
    logic        got, stopped;
    assign len        = raw ? 8'(N - 1) : 8'(N / 4 - 1);
    assign got        = rsp.r_valid && req.r_ready;
    assign batch_next = batch + (o_stride << LN);
    assign tile_next  = tile + (raw ? 32'(4 * N) : 32'(N));

    always_comb begin
        req         = '0;
        req.a_valid = a_todo;
        req.a_addr  = addr;
        req.a_write = 1'b1;
        req.a_len   = len;
        req.w_valid = w_todo;
        req.w_last  = (sent == len);
        req.r_ready = waiting;
        {dout_stop, req.w_strb, req.w_data} = dout;
    end
    assign pop  = w_todo && rsp.w_ready;
    assign idle = !busy && !q_busy && empty;

    always_ff @(posedge clk) begin
        if (rst) begin
            {a_todo, w_todo, waiting, stopped, err} <= '0;
            {sent, addr, tile, batch, wt} <= '0;
        end else if (go) begin
            err <= 1'b0;
            wt  <= 16'd0;
            {batch, tile, addr} <= {3{o_addr}};
        end else begin
            if (a_todo && rsp.a_ready) a_todo <= 1'b0;
            if (pop) begin
                sent    <= sent + 8'd1;
                stopped <= dout_stop;
                if (req.w_last) w_todo <= 1'b0;
            end
            if (!waiting && count > len[CW-1:0]) begin
                {a_todo, w_todo, waiting} <= 3'b111;
                sent <= 8'd0;
            end
            if (got) begin                         // 写进去了：算好下一次写到哪里
                waiting <= 1'b0;
                if (rsp.r_err) err <= 1'b1;
                if (!stopped) begin
                    addr <= addr + o_stride;       // 下一个输入
                end else if (wt != w_tiles - 16'd1) begin
                    wt   <= wt + 16'd1;            // 下一组权重
                    tile <= tile_next;
                    addr <= tile_next;
                end else begin
                    wt   <= 16'd0;                 // 下一批输入
                    {batch, tile, addr} <= {3{batch_next}};
                end
            end
        end
    end

    logic unused;
    assign unused = &{1'b0, full, rsp.r_data, rsp.r_last};
endmodule
