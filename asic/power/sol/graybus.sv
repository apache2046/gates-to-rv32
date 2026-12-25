// 发送端换成格雷码，接收端换回来。
module tx (
    input  logic       clk,
    input  logic [7:0] addr,
    output logic [7:0] bus
);
    always_ff @(posedge clk) bus <= addr ^ (addr >> 1);
endmodule

module rx (
    input  logic [7:0] bus,
    output logic [7:0] addr
);
    // 第 i 位 = 第 i 位往上所有位的异或
    always_comb
        for (int i = 0; i < 8; i++) addr[i] = ^(bus >> i);
endmodule
