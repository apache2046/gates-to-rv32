// 四位的环形计数器：0001 → 0010 → 0100 → 1000 → 0001，任何时候恰好有一位是 1。
// 复位把它放回 0001。它自己不会纠错：一旦变成两个 1 或者没有 1，就永远错下去。
module ring (
    input  logic       clk,
    input  logic       rst_n,               // 异步复位
    output logic [3:0] st
);
    dffr #(.INIT(1'b1)) u0 (.clk(clk), .rst_n(rst_n), .d(st[3]), .q(st[0]));
    for (genvar i = 1; i < 4; i++) begin : g
        dffr #(.INIT(1'b0)) u (.clk(clk), .rst_n(rst_n), .d(st[i-1]), .q(st[i]));
    end
endmodule
