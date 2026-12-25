// 取号机，换成 Wishbone（经典周期）的插头。寄存器和 apb_ticket 一样：
//   0x0  NEXT 读：拿到当前的号，然后加 1；写：改下一个号      0x4  TAKEN 读：一共发出去几张
// REG_ACK = 0：ack 由 cyc、stb 直接组合得出，一个周期就能完成一次；= 1：回答寄存一拍再给，路径短，一次要两个周期
module wb_ticket #(
    parameter bit REG_ACK = 1'b0
) (
    input  logic        clk,
    input  logic        rst,
    input  logic        cyc,            // 这一轮访问正在进行（可以包含好几次传输）
    input  logic        stb,            // 这个周期有一次传输
    input  logic        we,
    input  logic [31:0] adr,
    input  logic [31:0] dat_w,
    input  logic [3:0]  sel,            // 和 wstrb 一样：哪几个字节有效
    output logic [31:0] dat_r,
    output logic        ack,
    output logic        err
);
    logic [31:0] next, taken, value;
    logic        at_next, at_taken, hit, start;
    assign at_next  = (adr[11:2] == 10'd0);
    assign at_taken = (adr[11:2] == 10'd1);
    assign hit      = at_next || at_taken;
    assign value    = at_next ? next : at_taken ? taken : 32'd0;

    // 寄存一拍的回答
    logic        q_valid, q_hit;
    logic [31:0] q_value;
    always_ff @(posedge clk) begin
        q_valid <= !rst && REG_ACK && start;
        q_hit   <= hit;
        q_value <= value;
    end

    // start：真正处理这次传输的那个周期。正在回答的时候 stb 还举着，那是同一次，不能再处理一遍
    assign start = cyc && stb && !q_valid;
    assign ack   = REG_ACK ? (q_valid &&  q_hit) : (start &&  hit);
    assign err   = REG_ACK ? (q_valid && !q_hit) : (start && !hit);
    assign dat_r = REG_ACK ? q_value : value;

    always_ff @(posedge clk) begin
        if (rst) begin
            next  <= 32'd0;
            taken <= 32'd0;
        end else if (start && at_next) begin
            if (we) begin
                for (int i = 0; i < 4; i++)
                    if (sel[i]) next[8*i +: 8] <= dat_w[8*i +: 8];
            end else begin
                next  <= next + 32'd1;
                taken <= taken + 32'd1;
            end
        end
    end

    logic unused;
    assign unused = &{1'b0, adr[31:12], adr[1:0]};
endmodule
