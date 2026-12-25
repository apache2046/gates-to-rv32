// 存储器：任选一个地址盯住，不用给整块存储器做影子
module trick_pick (input logic clk, we, input logic [4:0] waddr, raddr1, raddr2,
                   input logic [31:0] wdata);
    logic [31:0] rdata1, rdata2;
    regfile dut (.clk, .we, .waddr, .wdata, .raddr1, .rdata1, .raddr2, .rdata2);

    (* anyconst *) logic [4:0] pick;            // 任意一个地址，从头到尾不变
    logic        known = 1'b0;                  // 写过没有
    logic [31:0] shadow;                        // 最后一次写进去的是什么
    always_ff @(posedge clk) if (we && waddr == pick) begin
        known  <= 1'b1;
        shadow <= wdata;
    end
`ifdef FIX
    always_comb assume (raddr1 == pick);        // 一直盯着它读，坏状态当场现形
`endif
    always_ff @(posedge clk)
        if (known && raddr1 == pick) assert (rdata1 == (pick == 5'd0 ? 32'd0 : shadow));
endmodule
