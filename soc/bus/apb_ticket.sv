// 取号机，挂在 APB 上。它是本章的“试纸”：总线多做一次、少做一次访问，号码马上就对不上。
//   0x0  NEXT    读：拿到当前的号，然后号码加 1；写：改下一个号
//   0x4  TAKEN   读：一共发出去几张；写：没有效果
//   其他地址     回答 pslverr = 1
// WAIT：在 ACCESS 阶段多等几个周期再给 pready，模拟慢的外设。
module apb_ticket #(
    parameter int WAIT = 0
) (
    input  logic        clk,
    input  logic        rst,
    input  logic        psel,
    input  logic        penable,
    input  logic        pwrite,
    input  logic [31:0] paddr,
    input  logic [31:0] pwdata,
    input  logic [3:0]  pstrb,
    output logic [31:0] prdata,
    output logic        pready,
    output logic        pslverr
);
    logic [31:0] next, taken;
    logic [3:0]  waited;                       // ACCESS 阶段已经等了几个周期
    logic        at_next, at_taken, done;

    assign at_next  = (paddr[11:2] == 10'd0);
    assign at_taken = (paddr[11:2] == 10'd1);

    assign pready  = (waited == 4'(WAIT));
    assign pslverr = done && !at_next && !at_taken;
    assign prdata  = at_next ? next : at_taken ? taken : 32'd0;

    // 一次传输里只有最后一个周期 done = 1。有副作用的动作只能放在这里，才会恰好做一次
    assign done = psel && penable && pready;

    always_ff @(posedge clk) begin
        if (rst) begin
            next   <= 32'd0;
            taken  <= 32'd0;
            waited <= 4'd0;
        end else begin
            waited <= (psel && penable && !pready) ? waited + 4'd1 : 4'd0;
            if (done && at_next) begin
                if (pwrite) begin
                    for (int i = 0; i < 4; i++)
                        if (pstrb[i]) next[8*i +: 8] <= pwdata[8*i +: 8];
                end else begin
                    next  <= next + 32'd1;
                    taken <= taken + 32'd1;
                end
            end
        end
    end

    logic unused;                              // 高位地址由桥译码；这里的寄存器都是整字的
    assign unused = &{1'b0, paddr[31:12], paddr[1:0]};
endmodule
