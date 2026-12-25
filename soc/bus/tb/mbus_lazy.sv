// 测试台用：夹在主设备和从设备之间的“慢性子”。每个通道随机卡住几个周期再放行，自己不违反任何规矩。
// PCT 是每个周期卡住的概率（百分之几）；on = 0 时就是一束直通的线。
`timescale 1ns/1ps
module mbus_lazy #(
    parameter int PCT  = 50,
    parameter int SEED = 7
) (
    input  logic           clk,
    input  logic           rst,
    input  logic           on,
    input  mbus_pkg::req_t up_req,           // 上面：接主设备
    output mbus_pkg::rsp_t up_rsp,
    output mbus_pkg::req_t dn_req,           // 下面：接从设备
    input  mbus_pkg::rsp_t dn_rsp
);
    int   seed = SEED;
    logic go_a = 1'b0, go_w = 1'b0, go_r = 1'b0;     // 1 = 放行
    logic a_moved, w_moved, r_moved;                 // 刚过去的那个上升沿上，握手完成了没有

    function automatic logic roll();
        roll = int'($unsigned($random(seed)) % 100) >= PCT;
    endfunction

    always_comb begin
        dn_req         = up_req;
        up_rsp         = dn_rsp;
        dn_req.a_valid = up_req.a_valid && go_a;
        up_rsp.a_ready = dn_rsp.a_ready && go_a;
        dn_req.w_valid = up_req.w_valid && go_w;
        up_rsp.w_ready = dn_rsp.w_ready && go_w;
        up_rsp.r_valid = dn_rsp.r_valid && go_r;
        dn_req.r_ready = up_req.r_ready && go_r;
    end

    always @(posedge clk) begin
        a_moved <= up_req.a_valid && up_rsp.a_ready;
        w_moved <= up_req.w_valid && up_rsp.w_ready;
        r_moved <= up_rsp.r_valid && up_req.r_ready;
    end

    // 放行之后就一直开着，直到这一拍握手完成：不然 valid 会中途撤掉，自己就犯规了
    always @(negedge clk) begin
        if (!on) begin
            go_a = 1'b1; go_w = 1'b1; go_r = 1'b1;
        end else begin
            if (rst || !go_a || a_moved || !up_req.a_valid) go_a = roll();
            if (rst || !go_w || w_moved || !up_req.w_valid) go_w = roll();
            if (rst || !go_r || r_moved || !dn_rsp.r_valid) go_r = roll();
        end
    end
endmodule
