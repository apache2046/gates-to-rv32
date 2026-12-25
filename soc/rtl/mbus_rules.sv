// mbus 的规矩，写成电路：每条规矩一根线，被违反的那个周期为 1。它只看，不驱动总线。
//   仿真：mbus_watch.sv 把它变成一句报错。形式验证：对方的规矩用 assume，自己的规矩用 assert。
//
//   m_bad  主设备违反了               s_bad  从设备违反了
//    [0] 请求没被收下就撤了或改了      [0] 响应没被取走就撤了或改了
//    [1] 写数据没被收下就撤了或改了    [1] 响应来得太早：没有请求，或者写数据还没收完
//    [2] burst 不是 2 的幂或没有对齐   [2] r_last 的位置不对
//    [3] w_last 的位置不对             [3] 上一次访问还没完，又收了一个请求
//                                      [4] 收了不属于这次访问的写数据
module mbus_rules (
    input  logic           clk,
    input  logic           rst,
    input  mbus_pkg::req_t req,
    input  mbus_pkg::rsp_t rsp,
    output logic [3:0]     m_bad,
    output logic [4:0]     s_bad
);
    logic fire_a, fire_w, fire_r;
    assign fire_a = req.a_valid && rsp.a_ready;
    assign fire_w = req.w_valid && rsp.w_ready;
    assign fire_r = rsp.r_valid && req.r_ready;

    // ── 这次访问走到哪里了 ──
    logic       busy, is_write, w_all;       // 请求已收下；它是写；写数据已收完
    logic [7:0] len;                         // 拍数 − 1
    logic [8:0] w_cnt, r_cnt;                // 已经收了几拍写数据、取走了几拍响应（最多 256）
    always_ff @(posedge clk) begin
        if (rst || (fire_r && rsp.r_last)) begin
            busy     <= 1'b0;
            is_write <= 1'b0;
            w_all    <= 1'b0;
            len      <= 8'd0;
            w_cnt    <= 9'd0;
            r_cnt    <= 9'd0;
        end else begin
            if (fire_a) begin
                busy     <= 1'b1;
                is_write <= req.a_write;
                len      <= req.a_len;
            end
            if (fire_w) begin
                w_cnt <= w_cnt + 9'd1;
                w_all <= req.w_last;
            end
            if (fire_r) r_cnt <= r_cnt + 9'd1;
        end
    end

    // ── 上个周期三个通道的样子，用来查“等待期间不许变” ──
    logic        a_wait, w_wait, r_wait;
    logic [40:0] a_was, a_now;
    logic [36:0] w_was, w_now;
    logic [33:0] r_was, r_now;
    assign a_now = {req.a_addr, req.a_write, req.a_len};
    assign w_now = {req.w_data, req.w_strb, req.w_last};
    assign r_now = {is_write ? 32'd0 : rsp.r_data, rsp.r_err, rsp.r_last};     // 写的响应里，r_data 没有意义
    always_ff @(posedge clk) begin
        a_wait <= !rst && req.a_valid && !rsp.a_ready;
        w_wait <= !rst && req.w_valid && !rsp.w_ready;
        r_wait <= !rst && rsp.r_valid && !req.r_ready;
        a_was  <= a_now;
        w_was  <= w_now;
        r_was  <= r_now;
    end

    // 长度从请求举起来的那个周期起就知道了
    logic       known, wr;
    logic [7:0] n;
    assign known = busy || req.a_valid;
    assign wr    = busy ? is_write : req.a_write;
    assign n     = busy ? len : req.a_len;

    logic [8:0] beats;                       // 拍数 1 … 256
    logic       pow2, aligned;
    assign beats   = {1'b0, req.a_len} + 9'd1;
    assign pow2    = (beats & (beats - 9'd1)) == 9'd0;
    assign aligned = (req.a_len == 8'd0) || (req.a_addr[1:0] == 2'd0 && (req.a_addr[9:2] & req.a_len) == 8'd0);

    assign m_bad[0] = a_wait && (!req.a_valid || a_now != a_was);
    assign m_bad[1] = w_wait && (!req.w_valid || w_now != w_was);
    assign m_bad[2] = req.a_valid && !(pow2 && aligned);
    assign m_bad[3] = (req.w_valid && known && wr && !w_all && req.w_last != (w_cnt == {1'b0, n}))
                   || (req.a_valid && !busy && req.a_write && w_all && w_cnt != {1'b0, n} + 9'd1);    // 写数据比请求先到的情形

    assign s_bad[0] = r_wait && (!rsp.r_valid || r_now != r_was);
    assign s_bad[1] = rsp.r_valid && !(busy && (!is_write || w_all));
    assign s_bad[2] = rsp.r_valid && busy && rsp.r_last != (is_write || r_cnt == {1'b0, len});
    assign s_bad[3] = fire_a && busy;
    assign s_bad[4] = fire_w && (w_all || (known && !wr));
endmodule
