// 一个从设备口的“门卫”：几个主设备都想用它时挑一个接通，等这次访问的最后一拍响应被取走，再挑下一个。
// 接通期间它只是一束选择器：不存数据，也不多花周期。
module mbus_port #(
    parameter int            NM     = 2,
    parameter logic [NM-1:0] URGENT = '0
) (
    input  logic                               clk,
    input  logic                               rst,
    input  logic [NM-1:0]                      want,     // 第 m 个主设备举着请求，而且地址归这个口
    input  logic [NM-1:0][mbus_pkg::REQ_W-1:0] m_req,
    output logic [NM-1:0]                      owner,    // 独热：这个周期接通的是谁；没有人就是 0
    output logic [NM-1:0]                      held,     // 正在进行的访问属于谁；空闲时是 0
    output mbus_pkg::rsp_t                     m_rsp,    // 给 owner 的响应
    output mbus_pkg::req_t                     s_req,
    input  mbus_pkg::rsp_t                     s_rsp
);
    // ── 接通谁：有访问在进行就不换人，空闲时听仲裁器的 ──
    logic [NM-1:0] grant;
    arb_rr #(.N(NM), .URGENT(URGENT)) u_arb (.clk, .rst, .req(want), .take(held == '0), .grant);
    assign owner = (held != '0) ? held : grant;

    logic [mbus_pkg::REQ_W-1:0] bundle;
    mbus_pkg::req_t             q;
    always_comb begin
        bundle = '0;
        for (int m = 0; m < NM; m++)
            if (owner[m]) bundle = bundle | m_req[m];
    end
    assign q = bundle;

    // ── 这次访问走到哪一步了 ──
    logic a_done, w_done, is_write;          // 请求已经收下；写数据已经收完；收下的请求是写
    logic w_open, fin;
    assign w_open = !w_done && (a_done ? is_write : (q.a_valid && q.a_write));
    assign fin    = s_rsp.r_valid && q.r_ready && s_rsp.r_last;

    // 收过的请求不再给从设备看第二遍；不属于这次访问的写数据挡在外面
    always_comb begin
        s_req         = q;
        s_req.a_valid = q.a_valid && !a_done;
        s_req.w_valid = q.w_valid && w_open;
        m_rsp         = s_rsp;
        m_rsp.a_ready = s_rsp.a_ready && !a_done;
        m_rsp.w_ready = s_rsp.w_ready && w_open;
    end

    always_ff @(posedge clk) begin
        if (rst || fin) begin
            held     <= '0;
            a_done   <= 1'b0;
            w_done   <= 1'b0;
            is_write <= 1'b0;
        end else begin
            if (a_done || (s_req.a_valid && s_rsp.a_ready)) held <= owner;
            if (s_req.a_valid && s_rsp.a_ready) begin
                a_done   <= 1'b1;
                is_write <= q.a_write;
            end
            if (s_req.w_valid && s_rsp.w_ready && q.w_last) w_done <= 1'b1;
        end
    end
endmodule
